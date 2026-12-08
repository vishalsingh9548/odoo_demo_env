from odoo import api, Command, fields, models, _
from .group import GROUP, accel_only, in_group
from odoo.exceptions import UserError


class AccelTraceWizard(models.TransientModel):
    _name = 'accel.trace.wizard'
    _description = 'Component Where-Used & Traceability'

    mode = fields.Selection([('forward', 'Drone serial → components inside it'),
                             ('reverse', 'Component serial → drones it went into')],
                            default='forward', required=True, help='Choose: parts inside a drone, or which drones used a part.', groups=GROUP)
    lot_id = fields.Many2one('stock.lot', 'Serial Number', required=True, help='Serial number you want to trace.', groups=GROUP)
    line_ids = fields.One2many('accel.trace.line', 'wizard_id', 'Result', help='Result of the trace.', groups=GROUP)

    @api.onchange('mode')
    def _onchange_mode(self):
        self.lot_id = False

    def _receipt_info(self, lot):
        """Vendor / PO / receipt date for a component serial."""
        ml = self.env['stock.move.line'].search([
            ('lot_id', '=', lot.id), ('state', '=', 'done'),
            ('picking_id.picking_type_code', '=', 'incoming')], order='date asc', limit=1)
        pick = ml.picking_id
        po = pick.purchase_id if pick and 'purchase_id' in pick._fields else self.env['purchase.order']
        return {'vendor_id': (po.partner_id or pick.partner_id).id, 'purchase_id': po.id,
                'picking_id': pick.id, 'receipt_date': ml.date}

    def _finished_mo_of(self, lot):
        ml = self.env['stock.move.line'].search([
            ('lot_id', '=', lot.id), ('state', '=', 'done'), ('move_id.production_id', '!=', False)], limit=1)
        return ml.move_id.production_id

    def _customer_of(self, lot):
        ml = self.env['stock.move.line'].search([
            ('lot_id', '=', lot.id), ('state', '=', 'done'),
            ('picking_id.picking_type_code', '=', 'outgoing')], order='date desc', limit=1)
        return ml.picking_id.partner_id

    def _forward(self, lot, level, vals):
        mo = self._finished_mo_of(lot)
        for ml in mo.move_raw_ids.move_line_ids.filtered(lambda m: m.lot_id):
            row = {'wizard_id': self.id, 'level': level, 'product_id': ml.product_id.id, 'lot_id': ml.lot_id.id,
                   'production_id': mo.id, 'indent': '— ' * level}
            row.update(self._receipt_info(ml.lot_id))
            vals.append(row)
            if level < 3 and self._finished_mo_of(ml.lot_id):
                self._forward(ml.lot_id, level + 1, vals)

    def _reverse(self, lot, level, vals):
        mls = self.env['stock.move.line'].search([
            ('lot_id', '=', lot.id), ('state', '=', 'done'), ('move_id.raw_material_production_id', '!=', False)])
        for mo in mls.move_id.raw_material_production_id:
            for fl in mo.move_finished_ids.move_line_ids.filtered(lambda m: m.lot_id):
                row = {'wizard_id': self.id, 'level': level, 'product_id': fl.product_id.id, 'lot_id': fl.lot_id.id,
                       'production_id': mo.id, 'indent': '— ' * level,
                       'customer_id': self._customer_of(fl.lot_id).id}
                vals.append(row)
                if level < 3:
                    self._reverse(fl.lot_id, level + 1, vals)

    @accel_only
    def action_trace(self):
        self.ensure_one()
        self.line_ids.unlink()
        vals = []
        if self.mode == 'forward':
            self._forward(self.lot_id, 0, vals)
        else:
            self._reverse(self.lot_id, 0, vals)
        if not vals:
            raise UserError(_('No traceability records found for serial %s.', self.lot_id.name))
        self.env['accel.trace.line'].create(vals)
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': self.id,
                'view_mode': 'form', 'target': 'new' if self.env.context.get('from_lot') else 'current'}


class AccelTraceLine(models.TransientModel):
    _name = 'accel.trace.line'
    _description = 'Traceability line'
    _order = 'id'

    wizard_id = fields.Many2one('accel.trace.wizard', ondelete='cascade', help='Trace this row belongs to.', groups=GROUP)
    level = fields.Integer(help='Depth in the parts tree.', groups=GROUP)
    indent = fields.Char(help='Indent used for display.', groups=GROUP)
    product_id = fields.Many2one('product.product', 'Component / Unit', help='Part or unit.', groups=GROUP)
    lot_id = fields.Many2one('stock.lot', 'Serial No.', help='Serial number.', groups=GROUP)
    vendor_id = fields.Many2one('res.partner', 'Vendor', help='Vendor who supplied it.', groups=GROUP)
    purchase_id = fields.Many2one('purchase.order', 'Purchase Order', help='Purchase order it was bought on.', groups=GROUP)
    picking_id = fields.Many2one('stock.picking', 'Receipt', help='Receipt it came in on.', groups=GROUP)
    receipt_date = fields.Datetime('Received On', help='Date it was received.', groups=GROUP)
    production_id = fields.Many2one('mrp.production', 'Built in MO', help='Manufacturing order it was built in.', groups=GROUP)
    customer_id = fields.Many2one('res.partner', 'Delivered To', help='Customer it was delivered to.', groups=GROUP)


class StockLot(models.Model):
    _inherit = 'stock.lot'

    accel_ticket_count = fields.Integer(compute='_compute_accel_counts', help='Helpdesk tickets for this serial.', groups=GROUP)
    accel_task_count = fields.Integer(compute='_compute_accel_counts', help='Repairs and visits for this serial.', groups=GROUP)
    accel_flight_count = fields.Integer(compute='_compute_accel_counts', help='Flight tests for this serial.', groups=GROUP)
    accel_amc_count = fields.Integer(compute='_compute_accel_counts', help='AMC contracts covering this serial.', groups=GROUP)
    accel_delivery_date = fields.Date('Delivered On', compute='_compute_accel_warranty', help='Date this unit was delivered to the customer.', groups=GROUP)
    accel_warranty_end = fields.Date('Warranty Until', compute='_compute_accel_warranty', help='Warranty end date (delivery date plus warranty period).', groups=GROUP)

    def _compute_accel_counts(self):
        for lot in self:
            lot.accel_ticket_count = self.env['helpdesk.ticket'].sudo().search_count([('lot_id', '=', lot.id)])
            lot.accel_task_count = self.env['project.task'].sudo().search_count([('accel_lot_id', '=', lot.id)])
            lot.accel_flight_count = self.env['accel.flight.test'].sudo().search_count([('lot_id', '=', lot.id)])
            lot.accel_amc_count = self.env['accel.amc.line'].sudo().search_count([('lot_id', '=', lot.id)])

    def _compute_accel_warranty(self):
        for lot in self:
            ml = self.env['stock.move.line'].search([
                ('lot_id', '=', lot.id), ('state', '=', 'done'),
                ('picking_id.picking_type_code', '=', 'outgoing')], order='date desc', limit=1)
            lot.accel_delivery_date = ml.date.date() if ml else False
            lot.accel_warranty_end = fields.Date.add(ml.date.date(), months=12) if ml else False

    def _accel_trace_action(self):
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'advance_drone.trace', 'name': _('Traceability by Serial'),
                'context': {'lot_id': self.id}}

    @accel_only
    def action_accel_trace(self):
        return self._accel_trace_action()

    @accel_only
    def action_accel_trace_reverse(self):
        return self._accel_trace_action()

    def _accel_act(self, model, name, domain):
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model,
                'view_mode': 'list,form', 'domain': domain}

    @accel_only
    def action_accel_tickets(self):
        return self._accel_act('helpdesk.ticket', _('Tickets'), [('lot_id', '=', self.id)])

    @accel_only
    def action_accel_tasks(self):
        return self._accel_act('project.task', _('Field Service / Repairs'), [('accel_lot_id', '=', self.id)])

    @accel_only
    def action_accel_flights(self):
        return self._accel_act('accel.flight.test', _('Flight Tests'), [('lot_id', '=', self.id)])

    @accel_only
    def action_accel_amc(self):
        return self._accel_act('accel.amc.line', _('AMC Contracts'), [('lot_id', '=', self.id)])
