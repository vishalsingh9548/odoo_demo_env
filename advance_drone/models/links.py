# -*- coding: utf-8 -*-
"""Flow chaining: every form gets a button that creates/opens the NEXT step, and the earlier form shows a smart
button to what it created (CRM -> Tender -> Trial MO -> RFQ/Flight test -> Order -> AMC -> Ticket -> Corrective action -> ECO)."""
from odoo import _, api, fields, models, Command
from .group import GROUP, accel_only, in_group
from odoo.exceptions import AccessError, UserError


def _form(model, res_id, name=None):
    return {'type': 'ir.actions.act_window', 'name': name or _('Record'), 'res_model': model,
            'res_id': res_id, 'view_mode': 'form', 'views': [(False, 'form')], 'target': 'current'}


def _go(env, model, res_id, name=None, extra=()):
    """Open the record just created ONLY if this user may see it; otherwise stay on the current form
    (the new smart button is there, and Odoo shows the access message only if they click it)."""
    try:
        for m in (model,) + tuple(extra):
            env[m].check_access('read')
        env[model].browse(res_id).check_access('read')
    except AccessError:
        return False
    return _form(model, res_id, name)


def _lst(name, model, domain, ctx=None):
    return {'type': 'ir.actions.act_window', 'name': name, 'res_model': model, 'domain': domain,
            'view_mode': 'list,form', 'context': ctx or {}}


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    accel_tender_ids = fields.One2many('accel.tender', 'lead_id', 'Tenders', help='Tenders created from this lead.', groups=GROUP)
    accel_tender_count = fields.Integer(compute='_compute_accel_tender_count', help='Number of tenders.', groups=GROUP)

    @api.depends('accel_tender_ids')
    def _compute_accel_tender_count(self):
        for rec in self:
            rec.accel_tender_count = len(rec.sudo().accel_tender_ids)

    @accel_only
    def action_accel_create_tender(self):
        self.ensure_one()
        if self.accel_tender_ids:
            return self.action_accel_open_tenders()
        if not self.partner_id:
            raise UserError(_('Set the Customer on this lead first.'))
        tender = self.env['accel.tender'].create({
            'partner_id': self.partner_id.id, 'lead_id': self.id, 'title': self.name,
            'tender_number': _('RFP-%s (enter customer RFP no.)', self.id),
            'estimated_value': self.expected_revenue, 'user_id': self.user_id.id or self.env.uid,
        })
        return _go(self.env, 'accel.tender', tender.id, _('Tender'))

    @accel_only
    def action_accel_open_tenders(self):
        self.ensure_one()
        if len(self.accel_tender_ids) == 1:
            return _form('accel.tender', self.accel_tender_ids.id, _('Tender'))
        return _lst(_('Tenders'), 'accel.tender', [('lead_id', '=', self.id)])


class AccelTender(models.Model):
    _inherit = 'accel.tender'

    @accel_only
    def action_start_trial(self):
        super().action_start_trial()
        if len(self) == 1 and self.trial_production_id:
            return _go(self.env, 'mrp.production', self.trial_production_id.id, _('Trial Unit MO'), extra=('quality.check',))
        return True

    @accel_only
    def action_open_lead(self):
        return _form('crm.lead', self.lead_id.id, _('CRM Lead'))

    @accel_only
    def action_open_trial_mo(self):
        return _form('mrp.production', self.trial_production_id.id, _('Trial Unit MO'))

    @accel_only
    def action_open_order(self):
        return _form('sale.order', self.sale_order_id.id, _('Quotation / Order'))

    @accel_only
    def action_open_flights(self):
        return _lst(_('Flight Tests'), 'accel.flight.test', [('production_id', '=', self.trial_production_id.id)])


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    accel_amc_count = fields.Integer(compute='_compute_accel_amc_count', help='AMC contracts covering this serial.', groups=GROUP)

    def _compute_accel_amc_count(self):


        for so in self:
            so.accel_amc_count = self.env['accel.amc.contract'].sudo().search_count([('sale_order_id', '=', so.id)])

    @api.depends('accel_tender_id', 'user_id', 'company_id')
    def _compute_warehouse_id(self):
        """Finished drones live in the assembly / dispatch warehouse (WH2), so every new order ships from there
        (or from the warehouse chosen on its tender). Parameter advance_drone.dispatch_warehouse_code can change it."""
        super()._compute_warehouse_id()
        if not in_group(self.env):
            return          # other users / other demos on the server keep Odoo's own default
        code = self.env['ir.config_parameter'].sudo().get_param('advance_drone.dispatch_warehouse_code', 'WH2')
        for order in self:
            if order.state not in ('draft', 'sent') and order.ids:
                continue
            wh = order.accel_tender_id.mfg_warehouse_id or self.env['stock.warehouse'].search(
                [('code', '=', code), ('company_id', '=', order.company_id.id)], limit=1)
            if wh:
                order.warehouse_id = wh

    @accel_only
    def action_accel_open_tender(self):
        return _form('accel.tender', self.accel_tender_id.id, _('Tender'))

    @accel_only
    def action_accel_create_amc(self):
        self.ensure_one()
        existing = self.env['accel.amc.contract'].search([('sale_order_id', '=', self.id)])
        if existing:
            return self.action_accel_open_amc()
        lines = []
        for ml in self.picking_ids.move_line_ids.filtered(lambda m: m.lot_id and m.state == 'done' and m.product_id.tracking == 'serial'):
            lines.append(Command.create({'product_id': ml.product_id.id, 'lot_id': ml.lot_id.id}))
        amc = self.env['accel.amc.contract'].create({
            'partner_id': self.partner_id.id, 'sale_order_id': self.id, 'line_ids': lines})
        return _go(self.env, 'accel.amc.contract', amc.id, _('AMC Contract'))

    @accel_only
    def action_accel_open_amc(self):
        recs = self.env['accel.amc.contract'].search([('sale_order_id', '=', self.id)])
        if len(recs) == 1:
            return _form('accel.amc.contract', recs.id, _('AMC Contract'))
        return _lst(_('AMC Contracts'), 'accel.amc.contract', [('sale_order_id', '=', self.id)])


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    accel_flight_count = fields.Integer(compute='_compute_accel_counts', help='Flight tests for this serial.', groups=GROUP)
    accel_po_count = fields.Integer(compute='_compute_accel_counts', help='RFQs / purchase orders raised from this order.', groups=GROUP)
    accel_transfer_count = fields.Integer(compute='_compute_accel_counts', help='Internal stock transfers raised for this order.', groups=GROUP)
    accel_tender_id = fields.Many2one('accel.tender', compute='_compute_accel_counts', help='The tender this order came from.', groups=GROUP)

    def _compute_accel_counts(self):
        for mo in self:
            mo.accel_flight_count = self.env['accel.flight.test'].sudo().search_count([('production_id', '=', mo.id)])
            mo.accel_po_count = self.env['purchase.order'].sudo().search_count([('origin', '=', mo.name)]) if mo.name else 0
            mo.accel_transfer_count = self.env['stock.picking'].sudo().search_count(
                [('origin', '=', mo.name), ('picking_type_code', '=', 'internal')]) if mo.name else 0
            mo.accel_tender_id = self.env['accel.tender'].sudo().search(
                ['|', ('trial_production_id', '=', mo.id), ('name', '=', mo.origin or '-')], limit=1)

    @accel_only
    def action_accel_create_flight_test(self):
        self.ensure_one()
        ft = self.env['accel.flight.test'].search([('production_id', '=', self.id)], limit=1)
        if not ft:
            ft = self.env['accel.flight.test'].create({
                'product_id': self.product_id.id, 'production_id': self.id,
                'lot_id': self.lot_producing_id.id or False})
        return _go(self.env, 'accel.flight.test', ft.id, _('Flight Test'))

    @accel_only
    def action_accel_open_flights(self):
        return _lst(_('Flight Tests'), 'accel.flight.test', [('production_id', '=', self.id)])

    @accel_only
    def action_accel_open_tender(self):
        return _form('accel.tender', self.accel_tender_id.id, _('Tender'))

    @api.model
    def _accel_free_qty(self, product, location):
        """Stock that can really be used: for serial/lot-tracked parts only quantities that carry a serial/lot."""
        if product.tracking == 'none':
            return max(product.with_context(location=location.id).free_qty, 0.0)
        quants = self.env['stock.quant'].sudo().search([
            ('product_id', '=', product.id), ('location_id', 'child_of', location.id),
            ('lot_id', '!=', False), ('quantity', '>', 0)])
        return max(sum(q.quantity - q.reserved_quantity for q in quants), 0.0)

    @api.model
    def _accel_short_qty(self, mv):
        """What this MO really lacks: need - (reserved for it WITH a serial where required + free usable stock)."""
        lines = mv.move_line_ids
        if mv.product_id.tracking != 'none':
            lines = lines.filtered('lot_id')
        reserved = sum(lines.mapped('quantity'))
        return max(0.0, mv.product_uom_qty - reserved - self._accel_free_qty(mv.product_id, mv.location_id))

    def _accel_drop_serialless(self):
        """Odoo may reserve a serial-tracked part WITHOUT any serial number (an empty placeholder). It only
        complains at 'Produce'. Drop such placeholders so the shortage shows up early and the buttons can fix it."""
        for mo in self:
            moves = mo.move_raw_ids.filtered(lambda m: m.product_id.tracking != 'none' and m.state not in ('done', 'cancel'))
            lines = moves.move_line_ids.filtered(lambda l: not l.lot_id)
            if lines:
                lines.write({'picked': False})
                lines.unlink()
                moves._recompute_state()

    def action_confirm(self):
        res = super().action_confirm()
        if in_group(self.env):
            self._accel_drop_serialless()
        return res

    def action_assign(self):
        res = super().action_assign()
        if in_group(self.env):
            self._accel_drop_serialless()
        return res

    @accel_only
    def action_accel_create_rfq(self):
        """Buy the short components: one RFQ per vendor (first vendor on each product), linked back by origin."""
        self.ensure_one()
        by_vendor, no_vendor = {}, []
        for mv in self.move_raw_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
            short = self._accel_short_qty(mv)
            if short <= 0.0001:
                continue
            seller = mv.product_id.seller_ids[:1]
            if not seller:
                no_vendor.append(mv.product_id.display_name)
                continue
            by_vendor.setdefault(seller.partner_id, []).append((mv.product_id, short))
        if not by_vendor:
            raise UserError(_('Nothing to buy: all components are available.') if not no_vendor else
                            _('Short components have no vendor set: %s', ', '.join(no_vendor)))
        if no_vendor:
            self.message_post(body=_('No vendor set, build or stock these in-house: %s', ', '.join(no_vendor)))
        pos = self.env['purchase.order']
        for vendor, items in by_vendor.items():
            pos |= self.env['purchase.order'].create({
                'partner_id': vendor.id, 'origin': self.name,
                # deliver straight into the warehouse that builds this MO (e.g. WH-2), so no extra transfer is needed
                'picking_type_id': (self.picking_type_id.warehouse_id.in_type_id.id or self.env['purchase.order']._default_picking_type().id),
                'order_line': [Command.create({'product_id': p.id, 'product_qty': q}) for p, q in items]})
        return (_go(self.env, 'purchase.order', pos.id, _('RFQ')) if len(pos) == 1 else
                _go(self.env, 'purchase.order', pos[:1].id, _('RFQ')) and _lst(_('RFQs'), 'purchase.order', [('id', 'in', pos.ids)]))

    @accel_only
    def action_accel_create_transfer(self):
        """Move short components from the other warehouse's stock (e.g. WH-1) to this MO's source location (WH-2)."""
        self.ensure_one()
        Picking = self.env['stock.picking']
        pending = Picking.search([('origin', '=', self.name), ('picking_type_code', '=', 'internal'),
                                  ('state', 'not in', ('done', 'cancel'))])
        if pending:
            return _form('stock.picking', pending[0].id, _('Internal Transfer')) if len(pending) == 1 else \
                _lst(_('Internal Transfers'), 'stock.picking', [('id', 'in', pending.ids)])
        dest = self.move_raw_ids[:1].location_id
        src_whs = self.env['stock.warehouse'].search([('lot_stock_id', '!=', dest.id), ('company_id', '=', self.company_id.id)])
        src_whs = src_whs.filtered(lambda w: not dest.parent_path.startswith(w.lot_stock_id.parent_path)) if dest else src_whs
        lines, src_wh = [], False
        missing = []
        for wh in src_whs:
            lines, missing = [], []
            for mv in self.move_raw_ids.filtered(lambda m: m.state not in ('done', 'cancel')):
                need = self._accel_short_qty(mv)
                if need <= 0:
                    continue
                avail = self._accel_free_qty(mv.product_id, wh.lot_stock_id)
                qty = min(need, avail)
                if qty < need:
                    missing.append('%s (%s short)' % (mv.product_id.display_name, int(need - qty) if need - qty == int(need - qty) else need - qty))
                if qty > 0:
                    lines.append(Command.create({
                        'name': mv.product_id.display_name, 'product_id': mv.product_id.id, 'product_uom_qty': qty,
                        'product_uom': mv.product_uom.id, 'location_id': wh.lot_stock_id.id, 'location_dest_id': mv.location_id.id}))
            if lines:
                src_wh = wh
                break
        if not lines:
            raise UserError(_('Nothing to transfer: no short component is available in the other warehouse yet. '
                              'Receive the purchase orders first.'))
        pick = Picking.create({
            'picking_type_id': src_wh.int_type_id.id, 'location_id': src_wh.lot_stock_id.id,
            'location_dest_id': dest.id, 'origin': self.name, 'move_ids': lines})
        pick.action_confirm()
        pick.action_assign()
        if missing:
            self.message_post(body=_('Still not available in %(wh)s, buy or stock these: %(p)s', wh=src_wh.name, p=', '.join(missing)))
        return _go(self.env, 'stock.picking', pick.id, _('Internal Transfer'))

    @accel_only
    def action_accel_open_transfers(self):
        return _lst(_('Internal Transfers'), 'stock.picking',
                    [('origin', '=', self.name), ('picking_type_code', '=', 'internal')])

    @accel_only
    def action_accel_open_pos(self):
        return _lst(_('Purchase Orders'), 'purchase.order', [('origin', '=', self.name)])

    @accel_only
    def action_accel_open_disposition(self):
        return _form('accel.qc.disposition', self.accel_disposition_id.id, _('QC Disposition'))


class AccelFlightTest(models.Model):
    _inherit = 'accel.flight.test'

    accel_ca_count = fields.Integer(compute='_compute_accel_ca_count', help='Number of corrective actions.', groups=GROUP)

    def _compute_accel_ca_count(self):
        for rec in self:
            rec.accel_ca_count = self.env['accel.corrective.action'].sudo().search_count([('flight_test_id', '=', rec.id)])

    @accel_only
    def action_accel_open_mo(self):
        return _form('mrp.production', self.production_id.id, _('Manufacturing Order'))

    @accel_only
    def action_accel_open_cas(self):
        cas = self.env['accel.corrective.action'].search([('flight_test_id', '=', self.id)])
        if len(cas) == 1:
            return _form('accel.corrective.action', cas.id, _('Corrective Action'))
        return _lst(_('Corrective Actions'), 'accel.corrective.action', [('flight_test_id', '=', self.id)])


class AccelCorrectiveAction(models.Model):
    _inherit = 'accel.corrective.action'

    @accel_only
    def action_raise_eco(self):
        super().action_raise_eco()
        if len(self) == 1 and self.eco_id:
            return _go(self.env, 'mrp.eco', self.eco_id.id, _('Engineering Change Order'))
        return True

    @accel_only
    def action_open_eco(self):
        return _form('mrp.eco', self.eco_id.id, _('Engineering Change Order'))

    @accel_only
    def action_open_flight(self):
        return _form('accel.flight.test', self.flight_test_id.id, _('Flight Test'))


class MrpEco(models.Model):
    _inherit = 'mrp.eco'

    accel_ca_count = fields.Integer(compute='_compute_accel_ca_count', help='Number of corrective actions.', groups=GROUP)

    def _compute_accel_ca_count(self):
        for rec in self:
            rec.accel_ca_count = self.env['accel.corrective.action'].sudo().search_count([('eco_id', '=', rec.id)])

    @accel_only
    def action_accel_open_ca(self):
        cas = self.env['accel.corrective.action'].search([('eco_id', '=', self.id)])
        if len(cas) == 1:
            return _form('accel.corrective.action', cas.id, _('Corrective Action'))
        return _lst(_('Corrective Actions'), 'accel.corrective.action', [('eco_id', '=', self.id)])


class HelpdeskTicket(models.Model):
    _inherit = 'helpdesk.ticket'

    @accel_only
    def action_accel_raise_ca(self):
        self.ensure_one()
        if not self.accel_ca_id:
            comp = self.accel_failed_component_id or self.product_id
            ca = self.env['accel.corrective.action'].create({
                'name': _('Field failure: %s', self.name), 'source': 'warranty',
                'product_id': comp.id if comp else False,
                'description': self.description or self.name, 'ticket_ids': [Command.link(self.id)]})
            self.accel_ca_id = ca
        return _go(self.env, 'accel.corrective.action', self.accel_ca_id.id, _('Corrective Action'))


class AmcContract(models.Model):
    _inherit = 'accel.amc.contract'

    @accel_only
    def action_open_sale_order(self):
        return _form('sale.order', self.sale_order_id.id, _('Sales Order'))
