from odoo import fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    vt_warranty_months = fields.Integer(string='Warranty (months)', help='Used to work out the warranty end date from the delivery date of a serial number.')
    vt_capacity_kwh = fields.Float(string='Capacity (kWh)', help='Storage capacity of a BESS cabinet. Quotes are priced by capacity.')


class ProductProduct(models.Model):
    _inherit = 'product.product'

    vt_warranty_months = fields.Integer(related='product_tmpl_id.vt_warranty_months', store=True)
