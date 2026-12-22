from odoo import api, fields, models

REPEAT_THRESHOLD = 2


class HelpdeskTicket(models.Model):
    _inherit = 'helpdesk.ticket'

    vt_failed_part_id = fields.Many2one('product.product', string='Failed Part', tracking=True,
                                        help='The component that failed in the field.')
    vt_warranty_state = fields.Selection(related='lot_id.vt_warranty_state', string='Warranty')
    vt_warranty_end = fields.Date(related='lot_id.vt_warranty_end', string='Warranty Ends')
    vt_repeat_failure = fields.Boolean(compute='_compute_vt_repeat', string='Repeat Failure')
    vt_corrective_id = fields.Many2one('vt.corrective.action', string='Corrective Action', readonly=True, copy=False)

    vt_part_ids = fields.Many2many('product.product', compute='_compute_vt_part_ids',
                                   help='Parts that went into the selected serial (for the Failed Part picker).')

    @api.depends('lot_id', 'product_id')
    def _compute_vt_part_ids(self):
        Prod = self.env['mrp.production']
        for t in self:
            parts = self.env['product.product']
            if t.lot_id:
                mos = Prod.search([('lot_producing_id', '=', t.lot_id.id), ('state', '=', 'done')])
                parts = mos.move_raw_ids.mapped('product_id')
            if not parts and t.product_id:
                boms = self.env['mrp.bom'].search([('product_tmpl_id', '=', t.product_id.product_tmpl_id.id)], limit=1)
                parts = boms.bom_line_ids.mapped('product_id')
            t.vt_part_ids = parts

    @api.onchange('lot_id')
    def _onchange_vt_lot(self):
        """Pick the serial and the product, customer and customer order fill themselves."""
        lot = self.lot_id
        if not lot:
            return
        self.product_id = lot.product_id
        done = self.env['stock.move.line'].search([
            ('lot_id', '=', lot.id), ('state', '=', 'done'), ('picking_code', '=', 'outgoing')],
            order='date desc', limit=1)
        so = done.move_id.sale_line_id.order_id or done.picking_id.sale_id
        if so:
            self.sale_order_id = so
            self.partner_id = so.partner_id
        self.vt_failed_part_id = False

    @api.depends('vt_failed_part_id')
    def _compute_vt_repeat(self):
        for ticket in self:
            ticket.vt_repeat_failure = bool(ticket.vt_failed_part_id) and self.search_count(
                [('vt_failed_part_id', '=', ticket.vt_failed_part_id.id)]) >= REPEAT_THRESHOLD

    @api.model_create_multi
    def create(self, vals_list):
        tickets = super().create(vals_list)
        tickets._vt_check_repeat()
        return tickets

    def write(self, vals):
        res = super().write(vals)
        if 'vt_failed_part_id' in vals:
            self._vt_check_repeat()
        return res

    def _vt_check_repeat(self):
        """The same part failing twice in the field flags a corrective action."""
        for ticket in self.filtered('vt_failed_part_id'):
            count = self.search_count([('vt_failed_part_id', '=', ticket.vt_failed_part_id.id)])
            if count >= REPEAT_THRESHOLD:
                action = self.env['vt.corrective.action']._raise_for(
                    ticket.vt_failed_part_id, vendor=ticket.lot_id.vt_vendor_id, lot=ticket.lot_id,
                    source='ticket', fail_count=count)
                ticket.sudo().vt_corrective_id = action

    def action_vt_raise_eco(self):
        """Feedback loop: send a field failure back to engineering as an ECO."""
        self.ensure_one()
        part = self.vt_failed_part_id or self.product_id
        action = self.vt_corrective_id or self.env['vt.corrective.action']._raise_for(
            part, vendor=self.lot_id.vt_vendor_id, lot=self.lot_id, source='ticket',
            fail_count=max(1, self.search_count([('vt_failed_part_id', '=', part.id)])))
        self.vt_corrective_id = action
        return action.action_raise_eco()

    def action_vt_open_so(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.sale_order_id.id,
                'view_mode': 'form'}
