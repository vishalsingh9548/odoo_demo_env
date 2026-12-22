from odoo import fields, models, tools


class VtVendorQuality(models.Model):
    """One row per incoming quality check, so reject rate can be sliced by vendor, part or month."""
    _name = 'vt.vendor.quality'
    _description = 'Vendor Quality (incoming QC)'
    _auto = False
    _order = 'control_date desc'

    vendor_id = fields.Many2one('res.partner', string='Vendor', readonly=True)
    product_id = fields.Many2one('product.product', string='Part', readonly=True)
    lot_id = fields.Many2one('stock.lot', string='Lot', readonly=True)
    picking_id = fields.Many2one('stock.picking', string='Receipt', readonly=True)
    control_date = fields.Datetime(string='Checked On', readonly=True)
    quality_state = fields.Selection([('pass', 'Passed'), ('fail', 'Failed')], readonly=True)
    passed = fields.Integer(readonly=True)
    failed = fields.Integer(readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW vt_vendor_quality AS (
                SELECT qc.id AS id, sp.partner_id AS vendor_id, qc.product_id, qc.lot_id, qc.picking_id,
                       qc.control_date, qc.quality_state,
                       (qc.quality_state = 'pass')::int AS passed,
                       (qc.quality_state = 'fail')::int AS failed
                  FROM quality_check qc
                  JOIN stock_picking sp ON sp.id = qc.picking_id
                  JOIN stock_picking_type spt ON spt.id = sp.picking_type_id AND spt.code = 'incoming'
                 WHERE qc.quality_state IN ('pass', 'fail')
            )""")
