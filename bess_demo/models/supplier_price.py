from odoo import api, fields, models


class SupplierInfo(models.Model):
    _inherit = 'product.supplierinfo'

    vt_duty_pct = fields.Float(string='Import Duty %')
    vt_freight_pct = fields.Float(string='Freight & Handling %')
    vt_price_company = fields.Monetary(string='Price (company currency)', compute='_compute_vt_landed', store=True,
                                       currency_field='vt_company_currency_id')
    vt_landed_company = fields.Monetary(string='Landed Cost (company currency)', compute='_compute_vt_landed', store=True,
                                        currency_field='vt_company_currency_id')
    vt_company_currency_id = fields.Many2one('res.currency', compute='_compute_vt_company_currency')
    vt_best = fields.Boolean(string='Best Rate', compute='_compute_vt_best')

    def _compute_vt_company_currency(self):
        for rec in self:
            rec.vt_company_currency_id = (rec.company_id or self.env.company).currency_id

    @api.depends('price', 'currency_id', 'vt_duty_pct', 'vt_freight_pct')
    def _compute_vt_landed(self):
        today = fields.Date.context_today(self)
        for rec in self:
            company = rec.company_id or self.env.company
            price = rec.currency_id._convert(rec.price, company.currency_id, company, today) if rec.currency_id else rec.price
            rec.vt_price_company = price
            rec.vt_landed_company = price * (1 + (rec.vt_duty_pct + rec.vt_freight_pct) / 100.0)

    def _compute_vt_best(self):
        for rec in self:
            peers = self.search([('product_tmpl_id', '=', rec.product_tmpl_id.id), ('product_id', 'in', [False, rec.product_id.id])])
            rec.vt_best = bool(peers) and rec.vt_landed_company <= min(peers.mapped('vt_landed_company'))
