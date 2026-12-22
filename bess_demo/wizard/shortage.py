from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import UserError


class VtShortageWizard(models.TransientModel):
    _name = 'vt.shortage.wizard'
    _description = 'Stock Check & Shortage'

    order_id = fields.Many2one('sale.order', required=True, readonly=True)
    line_ids = fields.One2many('vt.shortage.line', 'wizard_id')
    compare_vendors = fields.Boolean(string='Ask up to 3 vendors (to compare)', default=True)
    shortage_count = fields.Integer(compute='_compute_summary')
    promise_date = fields.Date(string='Earliest Date We Can Promise', compute='_compute_summary')
    summary = fields.Char(compute='_compute_summary')

    @api.depends('line_ids.shortage', 'line_ids.lead_days')
    def _compute_summary(self):
        today = fields.Date.context_today(self)
        for wiz in self:
            short = wiz.line_ids.filtered(lambda l: l.shortage > 0)
            wiz.shortage_count = len(short)
            build_days = max(wiz.order_id.order_line.product_id.mapped('sale_delay') or [0])
            wiz.promise_date = today + timedelta(days=max(short.mapped('lead_days') or [0]) + build_days)
            wiz.summary = ('%s component(s) short. Longest vendor lead time decides the date.' % len(short)
                           if short else 'All components are available. Ready to promise.')

    # -- how much of each product is truly free to use for THIS order:
    #    on hand minus what other jobs already reserved (what this order itself reserved is given back)
    def _free_stock(self, products):
        order = self.order_id
        wh = order.warehouse_id
        own = {}
        moves = order.mrp_production_ids.filtered(lambda m: m.state not in ('done', 'cancel')).move_raw_ids
        moves |= order.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')).move_ids
        for mv in moves.filtered(lambda m: m.state in ('assigned', 'partially_available')):
            own[mv.product_id.id] = own.get(mv.product_id.id, 0.0) + mv.quantity
        free = {}
        # only the main stock location counts: the Quarantine location and any lot flagged "Quarantined" are not usable
        loc = wh.lot_stock_id if wh else False
        quarantined = {}
        if loc:
            for q in self.env['stock.quant'].search([('product_id', 'in', [p.id for p in products]), ('location_id', 'child_of', loc.id),
                                                      ('lot_id.vt_quarantine', '=', True)]):
                quarantined[q.product_id.id] = quarantined.get(q.product_id.id, 0.0) + max(0.0, q.quantity - q.reserved_quantity)
        for prod in products:
            prod = prod.with_context(location=loc.id) if loc else prod
            free[prod.id] = max(0.0, prod.free_qty - quarantined.get(prod.id, 0.0) + own.get(prod.id, 0.0))
        return free

    # -- build the lines by exploding every BOM level down to the buyable parts.
    #    Free stock of a made-in-house part (module, board, cabinet) is used first;
    #    only the rest is broken down into its own components.
    def _explode(self, product, qty, acc, drawn, free, depth=0):
        bom = self.env['mrp.bom']._bom_find(product, company_id=self.order_id.company_id.id)[product]
        if not bom or depth > 6:
            acc[product] = acc.get(product, 0.0) + qty
            return
        if product.id not in free:
            free[product.id] = self._free_stock(product).get(product.id, 0.0)
        take = min(qty, free[product.id])
        if take > 0:
            drawn[product] = drawn.get(product, 0.0) + take
            free[product.id] -= take
            qty -= take
        if qty <= 0:
            return
        for line in bom.bom_line_ids:
            self._explode(line.product_id, qty * line.product_qty / (bom.product_qty or 1.0), acc, drawn, free, depth + 1)

    def _load_lines(self):
        self.ensure_one()
        need, drawn, free = {}, {}, {}
        for sol in self.order_id.order_line.filtered(lambda l: l.product_id and l.product_id.type == 'consu'):
            self._explode(sol.product_id, sol.product_uom_qty, need, drawn, free)
        lines = []
        # made-in-house parts covered from free stock (always "available")
        for product, qty in drawn.items():
            lines.append((0, 0, {'product_id': product.id, 'required': qty,
                                 'on_hand': qty + free.get(product.id, 0.0), 'incoming': 0.0,
                                 'vendor_id': False, 'lead_days': 0}))
        # buyable parts (what is left to find after using free stock above)
        leaf_free = self._free_stock(need.keys()) if need else {}
        for product, qty in need.items():
            seller = product.seller_ids.sorted(lambda s: s.vt_landed_company or s.price)[:1]
            lines.append((0, 0, {
                'product_id': product.id, 'required': qty,
                'on_hand': leaf_free.get(product.id, 0.0), 'incoming': product.incoming_qty,
                'vendor_id': seller.partner_id.id, 'lead_days': seller.delay if seller else 0,
            }))
        self.write({'line_ids': lines})

    def action_raise_rfq(self):
        self.ensure_one()
        short = self.line_ids.filtered(lambda l: l.shortage > 0)
        if not short:
            raise UserError('Nothing is short, so no RFQ is needed.')
        per_vendor = {}
        for line in short:
            sellers = line.product_id.seller_ids.sorted(lambda s: s.vt_landed_company or s.price)
            if not sellers:
                continue
            for seller in (sellers[:3] if self.compare_vendors else sellers[:1]):
                per_vendor.setdefault(seller.partner_id, []).append((line, seller))
        if not per_vendor:
            raise UserError('The short components have no vendor price list. Add vendors first.')
        orders = self.env['purchase.order']
        for vendor, items in per_vendor.items():
            orders |= self.env['purchase.order'].create({
                'partner_id': vendor.id,
                'origin': self.order_id.name,
                'vt_sale_order_id': self.order_id.id,
                'currency_id': items[0][1].currency_id.id or self.env.company.currency_id.id,
                'order_line': [(0, 0, {
                    'product_id': line.product_id.id, 'product_qty': line.shortage,
                    'price_unit': seller.price,
                    'date_planned': fields.Datetime.now() + timedelta(days=seller.delay),
                }) for line, seller in items],
            })
        if self.compare_vendors and len(orders) > 1:
            group = self.env['purchase.order.group'].create({})
            orders.write({'purchase_group_id': group.id})
        self.order_id.message_post(body='%s RFQ(s) raised for short components: %s' % (
            len(orders), ', '.join(orders.mapped('name'))))
        return self.order_id.action_vt_view_rfqs()


class VtShortageLine(models.TransientModel):
    _name = 'vt.shortage.line'
    _description = 'Shortage line'
    _order = 'shortage desc, id'

    wizard_id = fields.Many2one('vt.shortage.wizard', ondelete='cascade')
    product_id = fields.Many2one('product.product', string='Component', readonly=True)
    required = fields.Float(readonly=True)
    on_hand = fields.Float(string='Free Stock', readonly=True,
                          help='On hand minus what other jobs have already reserved.')
    incoming = fields.Float(readonly=True)
    shortage = fields.Float(compute='_compute_shortage', store=True)
    vendor_id = fields.Many2one('res.partner', string='Best Vendor', readonly=True)
    lead_days = fields.Integer(string='Lead Time (days)', readonly=True)
    status = fields.Selection([('ok', 'Available'), ('incoming', 'Covered by incoming'), ('short', 'Short')],
                              compute='_compute_shortage', store=True)

    @api.depends('required', 'on_hand', 'incoming')
    def _compute_shortage(self):
        for line in self:
            line.shortage = max(0.0, line.required - line.on_hand - line.incoming)
            if line.required <= line.on_hand:
                line.status = 'ok'
            elif line.shortage <= 0:
                line.status = 'incoming'
            else:
                line.status = 'short'
