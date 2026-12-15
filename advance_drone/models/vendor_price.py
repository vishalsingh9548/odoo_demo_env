from odoo import fields, models, tools
from .group import GROUP, accel_only, in_group


class AccelVendorPrice(models.Model):
    _name = 'accel.vendor.price'
    _description = 'Vendor Price Comparison (Custom report)'
    _auto = False
    _order = 'product_tmpl_id, price_inr'

    product_tmpl_id = fields.Many2one('product.template', 'Component', readonly=True, help='Component being compared.', groups=GROUP)
    partner_id = fields.Many2one('res.partner', 'Vendor', readonly=True, help='Vendor.', groups=GROUP)
    min_qty = fields.Float('MOQ', readonly=True, help='Minimum order quantity.', groups=GROUP)
    delay = fields.Integer('Lead Time (days)', readonly=True, help='Days the vendor needs to deliver.', groups=GROUP)
    price = fields.Float('Quoted Price', readonly=True, help='Price quoted by the vendor in its own currency.', groups=GROUP)
    currency_id = fields.Many2one('res.currency', 'Currency', readonly=True, help='Vendor currency.', groups=GROUP)
    price_inr = fields.Float('Price in INR', readonly=True, help='Quoted price converted to rupees.', groups=GROUP)
    last_po_price = fields.Float('Last PO Price', readonly=True, help='Price paid on our last PO.', groups=GROUP)
    rating = fields.Float('Vendor Rating', readonly=True, help='Vendor score out of 5.', groups=GROUP)
    qualification = fields.Selection([
        ('new', 'New'), ('evaluation', 'Under evaluation'), ('qualified', 'Qualified'),
        ('conditional', 'Conditional'), ('disqualified', 'Disqualified')], readonly=True, help='Vendor approval status.', groups=GROUP)
    is_best = fields.Boolean('Best Price', readonly=True, help='Tick = cheapest vendor for this part.', groups=GROUP)
    is_fastest = fields.Boolean('Shortest Lead Time', readonly=True, help='Tick = quickest vendor for this part.', groups=GROUP)
    company_id = fields.Many2one('res.company', 'Company', readonly=True, help='Company the price line belongs to (empty = shared).', groups=GROUP)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                WITH base AS (
                    SELECT si.id, si.product_tmpl_id, si.partner_id, si.min_qty, COALESCE(si.delay, 0) AS delay,
                           si.price, si.currency_id,
                           si.price / COALESCE(NULLIF((SELECT cr.rate FROM res_currency_rate cr
                                    WHERE cr.currency_id = si.currency_id ORDER BY cr.name DESC LIMIT 1), 0), 1)
                                AS price_inr,
                           (SELECT pol.price_unit FROM purchase_order_line pol
                              JOIN purchase_order po ON po.id = pol.order_id
                              JOIN product_product pp ON pp.id = pol.product_id
                             WHERE pp.product_tmpl_id = si.product_tmpl_id AND po.partner_id = si.partner_id
                               AND po.state IN ('purchase', 'done')
                             ORDER BY po.date_order DESC LIMIT 1) AS last_po_price,
                           p.accel_supplier_rating AS rating, p.accel_supplier_status AS qualification,
                           COALESCE(si.company_id, pt.company_id) AS company_id
                      FROM product_supplierinfo si
                      JOIN res_partner p ON p.id = si.partner_id
                      JOIN product_template pt ON pt.id = si.product_tmpl_id
                     WHERE si.product_tmpl_id IS NOT NULL
                )
                SELECT b.id, b.product_tmpl_id, b.partner_id, b.min_qty, b.delay, b.price, b.currency_id,
                       b.price_inr, b.last_po_price, b.rating, b.qualification, b.company_id,
                       (b.price_inr = MIN(b.price_inr) OVER (PARTITION BY b.product_tmpl_id)) AS is_best,
                       (b.delay = MIN(b.delay) OVER (PARTITION BY b.product_tmpl_id)) AS is_fastest
                  FROM base b
            )""" % self._table)
