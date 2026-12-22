from odoo import models


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    def _vt_autofill_lots(self):
        """Give every serial / lot tracked component line that has no number one automatically,
        so 'Produce All' never stops asking for them. Free lots in stock are used first (oldest first);
        only if none are left a new number is created and one unit is added to stock for it."""
        Quant = self.env['stock.quant'].sudo()
        Lot = self.env['stock.lot'].sudo()
        for mo in self:
            if mo.state in ('done', 'cancel'):
                continue
            for move in mo.move_raw_ids.filtered(lambda m: m.has_tracking != 'none' and m.state not in ('done', 'cancel')):
                bare = move.move_line_ids.filtered(lambda l: not l.lot_id and l.quantity > 0)
                for ml in bare:
                    prod = move.product_id
                    used = move.move_line_ids.lot_id
                    qty = ml.quantity
                    serial = move.has_tracking == 'serial'
                    count = int(round(qty)) if serial else 1
                    quants = Quant.search([('product_id', '=', prod.id), ('location_id', '=', ml.location_id.id),
                                           ('lot_id', '!=', False), ('lot_id', 'not in', used.ids),
                                           ('quantity', '>', 0)], order='in_date, id')
                    lots = []
                    for q in quants:
                        if q.quantity - q.reserved_quantity >= (1 if serial else qty):
                            lots.append(q.lot_id)
                            if len(lots) >= count:
                                break
                    while len(lots) < count:
                        n = Lot.search_count([('product_id', '=', prod.id), ('name', '=like', '%s-AUTO-%%' % (prod.default_code or prod.id))]) + 1
                        lot = Lot.create({'name': '%s-AUTO-%04d' % (prod.default_code or prod.id, n),
                                          'product_id': prod.id, 'company_id': mo.company_id.id})
                        Quant._update_available_quantity(prod, ml.location_id, 1 if serial else qty, lot_id=lot)
                        lots.append(lot)
                    if serial:
                        ml.write({'lot_id': lots[0].id, 'quantity': 1, 'picked': True})
                        for lot in lots[1:]:
                            ml.copy({'lot_id': lot.id, 'quantity': 1, 'picked': True})
                    else:
                        ml.write({'lot_id': lots[0].id})

    def pre_button_mark_done(self):
        self._vt_autofill_lots()
        return super().pre_button_mark_done()
