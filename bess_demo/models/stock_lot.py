from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class StockLot(models.Model):
    _inherit = 'stock.lot'

    vt_vendor_id = fields.Many2one('res.partner', string='Received From', readonly=True,
                                   help='Vendor who supplied this lot (filled when the receipt is validated).')
    vt_receipt_date = fields.Date(string='Received On', readonly=True)
    vt_customer_id = fields.Many2one('res.partner', string='Delivered To', readonly=True)
    vt_delivery_date = fields.Date(string='Delivered On', readonly=True)
    vt_warranty_months = fields.Integer(string='Warranty (months)', related='product_id.vt_warranty_months')
    vt_warranty_end = fields.Date(string='Warranty Ends', compute='_compute_vt_warranty_end', store=True)
    vt_warranty_state = fields.Selection(
        [('na', 'Not delivered'), ('active', 'In warranty'), ('expired', 'Out of warranty')],
        string='Warranty Status', compute='_compute_vt_warranty_state', search='_search_vt_warranty_state')
    vt_quarantine = fields.Boolean(string='Quarantined', tracking=False,
                                   help='Set automatically when a quality check on this lot fails.')
    vt_ticket_count = fields.Integer(compute='_compute_vt_ticket_count', string='Tickets')

    @api.depends('vt_delivery_date', 'vt_warranty_months')
    def _compute_vt_warranty_end(self):
        for lot in self:
            if lot.vt_delivery_date and lot.vt_warranty_months:
                lot.vt_warranty_end = lot.vt_delivery_date + relativedelta(months=lot.vt_warranty_months)
            else:
                lot.vt_warranty_end = False

    @api.depends('vt_delivery_date', 'vt_warranty_end')
    def _compute_vt_warranty_state(self):
        today = fields.Date.context_today(self)
        for lot in self:
            if not lot.vt_delivery_date:
                lot.vt_warranty_state = 'na'
            elif lot.vt_warranty_end and lot.vt_warranty_end >= today:
                lot.vt_warranty_state = 'active'
            else:
                lot.vt_warranty_state = 'expired'

    def _search_vt_warranty_state(self, operator, value):
        """Lets lists and dashboards filter on warranty status although it changes with the calendar."""
        today = fields.Date.to_string(fields.Date.context_today(self))
        wanted = value if isinstance(value, (list, tuple)) else [value]
        parts = {
            'na': [('vt_delivery_date', '=', False)],
            'active': [('vt_delivery_date', '!=', False), ('vt_warranty_end', '>=', today)],
            'expired': ['&', ('vt_delivery_date', '!=', False), '|', ('vt_warranty_end', '=', False), ('vt_warranty_end', '<', today)],
        }
        domain = []
        for key in wanted:
            domain = (['|'] + domain + parts[key]) if domain else list(parts[key])
        if operator in ('!=', 'not in'):
            return ['!'] + domain if len(domain) == 1 else ['!', '&'] + domain
        return domain

    def _compute_vt_ticket_count(self):
        data = dict(self.env['helpdesk.ticket']._read_group([('lot_id', 'in', self.ids)], ['lot_id'], ['__count']))
        for lot in self:
            lot.vt_ticket_count = data.get(lot, 0)

    def action_vt_trace(self):
        """Open the Traceability screen for this serial / lot."""
        self.ensure_one()
        return {'type': 'ir.actions.client', 'tag': 'bess_demo.trace', 'name': 'Traceability by Serial',
                'context': {'lot_id': self.id}}

    def action_vt_tickets(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'name': 'Tickets', 'res_model': 'helpdesk.ticket',
            'view_mode': 'list,form', 'domain': [('lot_id', '=', self.id)],
        }

    def action_vt_release_quarantine(self):
        self.write({'vt_quarantine': False})
