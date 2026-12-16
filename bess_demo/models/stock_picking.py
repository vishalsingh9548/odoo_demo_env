from odoo import fields, models


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def _action_done(self):
        res = super()._action_done()
        today = fields.Date.context_today(self)
        for picking in self.filtered(lambda p: p.state == 'done'):
            lots = picking.move_line_ids.lot_id
            if not lots:
                continue
            if picking.picking_type_code == 'incoming' and picking.partner_id:
                lots.filtered(lambda l: not l.vt_vendor_id).write(
                    {'vt_vendor_id': picking.partner_id.id, 'vt_receipt_date': today})
            elif picking.picking_type_code == 'outgoing' and picking.partner_id:
                lots.write({'vt_customer_id': picking.partner_id.id, 'vt_delivery_date': today})
        return res
