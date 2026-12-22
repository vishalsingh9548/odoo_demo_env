from odoo import api, Command, fields, models, _
from odoo.exceptions import UserError


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    vt_sale_order_id = fields.Many2one('sale.order', string='Customer Order', index=True, copy=False,
                                       help='The customer order this purchase was raised for (shortage check).')
    vt_is_subcontract = fields.Boolean(compute='_compute_vt_is_subcontract', string='Subcontract Order')

    @api.depends('partner_id', 'order_line.product_id')
    def _compute_vt_is_subcontract(self):
        Bom = self.env['mrp.bom']
        for po in self:
            po.vt_is_subcontract = any(
                Bom.search_count([('type', '=', 'subcontract'), ('product_tmpl_id', '=', l.product_id.product_tmpl_id.id),
                                  ('subcontractor_ids', 'in', po.partner_id.ids)])
                for l in po.order_line if l.product_id)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    vt_purchase_ids = fields.One2many('purchase.order', 'vt_sale_order_id', string='Purchases for this order')
    vt_rfq_count = fields.Integer(compute='_compute_vt_po_counts')
    vt_po_count = fields.Integer(compute='_compute_vt_po_counts')
    vt_subcontract_count = fields.Integer(compute='_compute_vt_po_counts')

    @api.depends('vt_purchase_ids.state')
    def _compute_vt_po_counts(self):
        for so in self:
            subs = so.vt_purchase_ids.filtered('vt_is_subcontract')
            states = (so.vt_purchase_ids - subs).mapped('state')
            so.vt_subcontract_count = len(subs.filtered(lambda p: p.state != 'cancel'))
            so.vt_rfq_count = len([s for s in states if s in ('draft', 'sent', 'to approve')])
            so.vt_po_count = len([s for s in states if s in ('purchase', 'done')])

    def action_vt_shortage(self):
        """Stock check on the quote: can we promise a date?"""
        self.ensure_one()
        wiz = self.env['vt.shortage.wizard'].create({'order_id': self.id})
        wiz._load_lines()
        return {'type': 'ir.actions.act_window', 'name': 'Stock Check & Shortage', 'res_model': 'vt.shortage.wizard',
                'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}

    def _vt_open_purchases(self, name, states, subcontract=False):
        self.ensure_one()
        pos = self.vt_purchase_ids.filtered(lambda p: bool(p.vt_is_subcontract) == subcontract and p.state in states)
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': 'purchase.order',
                'view_mode': 'list,form',
                'domain': [('id', 'in', pos.ids)],
                'context': {'create': False}}

    def action_vt_view_rfqs(self):
        return self._vt_open_purchases('RFQs for %s' % self.name, ['draft', 'sent', 'to approve'])

    def action_vt_create_ticket(self):
        """Open a new support ticket for this order's customer, with the order and cabinet filled in."""
        self.ensure_one()
        cab = self.order_line.filtered(
            lambda l: l.product_id.default_code and l.product_id.default_code.startswith('BESS-')).product_id[:1]
        ctx = {'default_partner_id': self.partner_id.id, 'default_sale_order_id': self.id}
        if cab:
            ctx['default_product_id'] = cab.id
        return {'type': 'ir.actions.act_window', 'name': _('New Support Ticket'), 'res_model': 'helpdesk.ticket',
                'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current', 'context': ctx}

    def action_vt_create_subcontract(self):
        """Raise the subcontract PO (e.g. PCBA boards to Pragati) for this order without leaving it."""
        self.ensure_one()
        Bom = self.env['mrp.bom']
        need = {}
        for line in self.order_line.filtered(lambda l: l.product_id and l.product_uom_qty):
            bom = Bom._bom_find(line.product_id, company_id=self.company_id.id)[line.product_id]
            if not bom:
                continue
            qty = line.product_uom._compute_quantity(line.product_uom_qty, line.product_id.uom_id)
            _boms, lines = bom.explode(line.product_id, qty / (bom.product_qty or 1.0))
            for bom_line, data in lines:
                prod = bom_line.product_id
                sub = Bom.search([('type', '=', 'subcontract'), ('product_tmpl_id', '=', prod.product_tmpl_id.id)], limit=1)
                if sub and sub.subcontractor_ids:
                    key = (sub.subcontractor_ids[0].id, prod.id)
                    need[key] = need.get(key, 0.0) + data['qty']
        if not need:
            raise UserError(_('Nothing on this order is made by a subcontractor.'))
        pos = self.env['purchase.order']
        for vendor in sorted({v for v, _p in need}):
            pos |= self.env['purchase.order'].create({
                'partner_id': vendor, 'vt_sale_order_id': self.id, 'origin': self.name,
                'order_line': [(0, 0, {'product_id': p, 'product_qty': q}) for (v, p), q in need.items() if v == vendor]})
        self.message_post(body=_('Subcontract order(s) raised: %s', ', '.join(pos.mapped('name'))))
        if len(pos) == 1:
            return {'type': 'ir.actions.act_window', 'res_model': 'purchase.order', 'res_id': pos.id, 'view_mode': 'form'}
        return {'type': 'ir.actions.act_window', 'name': 'Subcontract Orders', 'res_model': 'purchase.order',
                'view_mode': 'list,form', 'domain': [('id', 'in', pos.ids)]}

    def action_vt_view_subcontract(self):
        return self._vt_open_purchases('Subcontracting for %s' % self.name,
                                       ['draft', 'sent', 'to approve', 'purchase', 'done'], subcontract=True)

    def action_vt_view_pos(self):
        return self._vt_open_purchases('Purchase Orders for %s' % self.name, ['purchase', 'done'])


class SaleOrderLinks(models.Model):
    _inherit = 'sale.order'

    vt_source_order_id = fields.Many2one(
        'sale.order', string='Cabinet Order', copy=False, index=True,
        domain="[('partner_id', '=', partner_id), ('is_subscription', '=', False)]",
        help='The BESS cabinet sale this software / AMC subscription belongs to.')
    vt_linked_subscription_ids = fields.One2many('sale.order', 'vt_source_order_id', string='Subscriptions / AMC')
    vt_subscription_count = fields.Integer(compute='_compute_vt_links')
    vt_amc_count = fields.Integer(compute='_compute_vt_links')
    vt_ticket_ids = fields.One2many('helpdesk.ticket', 'sale_order_id', string='Support Tickets')
    vt_ticket_count = fields.Integer(compute='_compute_vt_links')

    @api.depends('vt_linked_subscription_ids', 'vt_ticket_ids')
    def _compute_vt_links(self):
        for so in self:
            amc = so.vt_linked_subscription_ids.filtered(
                lambda o: any(l.product_id.default_code == 'AMC-BESS' for l in o.order_line))
            so.vt_amc_count = len(amc)
            so.vt_subscription_count = len(so.vt_linked_subscription_ids) - len(amc)
            so.vt_ticket_count = len(so.vt_ticket_ids)

    @api.onchange('partner_id', 'is_subscription')
    def _onchange_vt_source_order(self):
        """A subscription defaults to the customer's latest confirmed cabinet order."""
        if self.is_subscription and self.partner_id and not self.vt_source_order_id:
            self.vt_source_order_id = self.search([
                ('partner_id', '=', self.partner_id.id), ('is_subscription', '=', False),
                ('state', '=', 'sale')], order='date_order desc', limit=1)

    @api.model_create_multi
    def create(self, vals_list):
        orders = super().create(vals_list)
        for so in orders.filtered(lambda o: o.is_subscription and not o.vt_source_order_id and o.partner_id):
            so.vt_source_order_id = self.search([
                ('partner_id', '=', so.partner_id.id), ('is_subscription', '=', False),
                ('state', '=', 'sale')], order='date_order desc', limit=1)
        return orders

    def action_vt_open_source(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': self.vt_source_order_id.id,
                'view_mode': 'form'}

    def _vt_open_subs(self, name, amc):
        self.ensure_one()
        op = '=' if amc else '!='
        subs = self.vt_linked_subscription_ids.filtered(
            lambda o: any(l.product_id.default_code == 'AMC-BESS' for l in o.order_line) == amc)
        return {'type': 'ir.actions.act_window', 'name': name, 'res_model': 'sale.order',
                'view_mode': 'list,form', 'domain': [('id', 'in', subs.ids)], 'context': {'create': False}}

    def action_vt_view_subscriptions(self):
        return self._vt_open_subs('Software Subscriptions', False)

    def action_vt_view_amc(self):
        return self._vt_open_subs('AMC Contracts', True)

    def action_vt_view_tickets(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': 'Support Tickets', 'res_model': 'helpdesk.ticket',
                'view_mode': 'list,form', 'domain': [('sale_order_id', '=', self.id)],
                'context': {'create': False}}



class SaleOrderAmcContract(models.Model):
    _inherit = 'sale.order'

    vt_amc_contract_count = fields.Integer(compute='_compute_vt_amc_contract_count')

    def _compute_vt_amc_contract_count(self):
        for so in self:
            so.vt_amc_contract_count = self.env['vt.amc.contract'].search_count([('sale_order_id', '=', so.id)])

    def action_vt_create_amc_contract(self):
        """AMC contract for the delivered cabinets: the shipped serials fill the Covered Units."""
        self.ensure_one()
        existing = self.env['vt.amc.contract'].search([('sale_order_id', '=', self.id)])
        if existing:
            return self.action_vt_open_amc_contract()
        checklist = self.env.ref('bess_demo.vt_checklist_bess', raise_if_not_found=False)
        lines = []
        for ml in self.picking_ids.move_line_ids.filtered(
                lambda m: m.lot_id and m.state == 'done' and m.product_id.tracking == 'serial'):
            lines.append(Command.create({'product_id': ml.product_id.id, 'lot_id': ml.lot_id.id,
                                         'checklist_id': checklist.id if checklist else False}))
        amc = self.env['vt.amc.contract'].create({
            'partner_id': self.partner_id.id, 'sale_order_id': self.id, 'line_ids': lines})
        return {'type': 'ir.actions.act_window', 'name': _('AMC Contract'), 'res_model': 'vt.amc.contract',
                'res_id': amc.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}

    def action_vt_open_amc_contract(self):
        recs = self.env['vt.amc.contract'].search([('sale_order_id', '=', self.id)])
        if len(recs) == 1:
            return {'type': 'ir.actions.act_window', 'name': _('AMC Contract'), 'res_model': 'vt.amc.contract',
                    'res_id': recs.id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}
        return {'type': 'ir.actions.act_window', 'name': _('AMC Contracts'), 'res_model': 'vt.amc.contract',
                'domain': [('sale_order_id', '=', self.id)], 'view_mode': 'list,form'}
