# -*- coding: utf-8 -*-
"""Backend of the Traceability screen: type a serial / lot, get its whole life
(vendor, PO, receipt, QC, build, parts inside, delivery, invoice, tickets)."""
from odoo import _, api, fields, models
from odoo.exceptions import AccessError


class VtDashboardTrace(models.AbstractModel):
    _inherit = 'vt.dashboard'

    # ---------------------------------------------------------------- small helpers
    def _t_act(self, model, domain=None, name=None, res_id=None):
        return {'type': 'ir.actions.act_window', 'res_model': model, 'name': name or self.env[model]._description,
                'domain': domain or [], 'res_id': res_id or False,
                'views': [[False, 'form']] if res_id else [[False, 'list'], [False, 'form']], 'target': 'current'}

    def _t_rec(self, rec):
        return self._t_act(rec._name, res_id=rec.id, name=rec.display_name) if rec else None

    def _t_dt(self, value):
        return value.strftime('%d %b %Y') if value else ''

    def _t_pair(self, key, rec):
        return {'k': key, 'v': rec[:1].display_name if rec else '—', 'action': self._t_rec(rec[:1]) if rec else None}

    def _t_check_access(self):
        if not self.env.user.has_group('base.group_user'):
            raise AccessError(_('You need access to view traceability.'))

    # ---------------------------------------------------------------- search box
    @api.model
    def trace_suggest(self, term):
        self._t_check_access()
        lots = self.env['stock.lot'].sudo().search([('name', 'ilike', term or '')], limit=8, order='name')
        return [{'id': l.id, 'name': l.name, 'product': l.product_id.display_name} for l in lots]

    # ---------------------------------------------------------------- pieces of the story
    def _t_receipt(self, lot):
        ml = self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('state', '=', 'done'),
                                                 ('picking_id.picking_type_code', '=', 'incoming')], order='date asc', limit=1)
        pick = ml.picking_id
        return pick, (pick.purchase_id if pick else self.env['purchase.order']), ml.date

    def _t_qc(self, lot):
        Check = self.env['quality.check']
        checks = Check.search([('lot_id', '=', lot.id), ('quality_state', '!=', 'none')])
        if not checks:
            picks = self.env['stock.move.line'].search([('lot_id', '=', lot.id)]).picking_id
            checks = Check.search([('picking_id', 'in', picks.ids), ('quality_state', '!=', 'none'),
                                   ('product_id', '=', lot.product_id.id)])
        if not checks:
            return ('n/a', 'mute')
        return ('Fail', 'bad') if any(c.quality_state == 'fail' for c in checks) else ('Pass', 'ok')

    def _t_mo_of(self, lot):
        ml = self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('state', '=', 'done'),
                                                 ('move_id.production_id', '!=', False)], limit=1)
        return ml.move_id.production_id

    def _t_components(self, lot, level, rows):
        mo = self._t_mo_of(lot)
        for ml in mo.move_raw_ids.move_line_ids.filtered(lambda m: m.lot_id and m.lot_id != lot):
            pick, po, rdate = self._t_receipt(ml.lot_id)
            qc = self._t_qc(ml.lot_id)
            sub_mo = self._t_mo_of(ml.lot_id)
            vendor = (po.partner_id or pick.partner_id).name or (('Built in %s' % sub_mo.name) if sub_mo else 'Opening stock')
            rows.append({'level': level, 'product': ml.product_id.display_name, 'lot_id': ml.lot_id.id, 'lot': ml.lot_id.name,
                         'vendor': vendor, 'vendor_action': self._t_rec(po.partner_id) if po else None,
                         'po': po.name or '', 'po_action': self._t_rec(po) if po else None,
                         'received': self._t_dt(rdate), 'qc': qc[0], 'qc_tone': qc[1]})
            if level < 3 and sub_mo:
                self._t_components(ml.lot_id, level + 1, rows)

    @api.model
    def _t_check_domain(self, lot, product, mls):
        built = mls.move_id.production_id
        return ['|', '|', ('lot_id', '=', lot.id),
                '&', ('picking_id', 'in', mls.picking_id.ids), ('product_id', '=', product.id),
                '&', ('production_id', 'in', built.ids), ('product_id', '=', product.id)]

    # ---------------------------------------------------------------- the whole trace
    @api.model
    def trace(self, lot_id=None, name=None):
        self._t_check_access()
        self = self.sudo()  # read-only cross-department view; opening a linked record still checks rights
        Lot, Line = self.env['stock.lot'], self.env['stock.move.line']
        lot = Lot.browse(lot_id).exists() if lot_id else Lot.search([('name', '=ilike', (name or '').strip())], limit=1)
        if not lot:
            return {'error': _('No serial or lot number found for "%s".', name or '')}
        product = lot.product_id
        mls = Line.search([('lot_id', '=', lot.id), ('state', '=', 'done')], order='date desc, id desc')
        quant = self.env['stock.quant'].search([('lot_id', '=', lot.id), ('quantity', '>', 0),
                                                ('location_id.usage', '=', 'internal')], limit=1)
        out = mls.filtered(lambda m: m.picking_id.picking_type_code == 'outgoing')[:1]
        customer = self.env['res.partner']
        status, tone = _('Unknown'), 'mute'
        if quant:
            status, tone = _('In stock · %s', quant.location_id.complete_name), 'info'
        if out and not quant:
            customer = out.picking_id.partner_id
            status, tone = _('Delivered to %s', customer.name), 'ok'
        consumed = mls.filtered(lambda m: m.move_id.raw_material_production_id)[:1]
        if consumed and not quant and not out:
            m = consumed.move_id.raw_material_production_id
            status, tone = _('Built into %s', m.lot_producing_id.name or m.name), 'info'
        if mls.filtered(lambda m: m.location_dest_id.scrap_location):
            status, tone = _('Scrapped'), 'bad'
        if lot.vt_quarantine:
            status, tone = _('QUARANTINED · %s', status), 'bad'
        mo = self._t_mo_of(lot)
        sale = out.picking_id.sale_id if out else self.env['sale.order']
        invoices = sale.invoice_ids.filtered(lambda i: i.state == 'posted')
        pick_in, po, rdate = self._t_receipt(lot)

        comps, used = [], []
        self._t_components(lot, 0, comps)
        for ml in Line.search([('lot_id', '=', lot.id), ('state', '=', 'done'), ('move_id.raw_material_production_id', '!=', False)]):
            m = ml.move_id.raw_material_production_id
            for u in m.move_finished_ids.move_line_ids.filtered('lot_id'):
                d = Line.search([('lot_id', '=', u.lot_id.id), ('state', '=', 'done'),
                                 ('picking_id.picking_type_code', '=', 'outgoing')], order='date desc', limit=1)
                used.append({'lot_id': u.lot_id.id, 'lot': u.lot_id.name, 'product': u.product_id.display_name, 'mo': m.name,
                             'mo_action': self._t_rec(m), 'customer': d.picking_id.partner_id.name or '',
                             'delivered': self._t_dt(d.date)})

        ev = []
        for ml in mls:
            pt, mv = ml.picking_id.picking_type_code, ml.move_id
            if pt == 'incoming':
                kind = _('Received from subcontractor') if mv.is_subcontract else _('Received in %s', ml.location_dest_id.warehouse_id.code or ml.location_dest_id.name)
                ev.append((ml.date, kind, _('Vendor %(v)s · %(p)s', v=ml.picking_id.partner_id.name or '', p=ml.picking_id.purchase_id.name or ''), 'ok', self._t_rec(ml.picking_id)))
            elif pt == 'outgoing':
                ev.append((ml.date, _('Delivered to customer'), _('%(c)s · %(p)s', c=ml.picking_id.partner_id.name or '', p=ml.picking_id.name), 'ok', self._t_rec(ml.picking_id)))
            elif pt == 'internal':
                ev.append((ml.date, _('Moved %(a)s → %(b)s', a=ml.location_id.name, b=ml.location_dest_id.name), ml.picking_id.name, '', self._t_rec(ml.picking_id)))
            elif mv.production_id:
                ev.append((ml.date, _('Built · %s', mv.production_id.name), _('BOM %s', mv.production_id.bom_id.code or mv.production_id.bom_id.display_name or ''), 'ok', self._t_rec(mv.production_id)))
            elif mv.raw_material_production_id:
                m = mv.raw_material_production_id
                ev.append((ml.date, _('Consumed in %s', m.name), _('into %s', m.lot_producing_id.name or m.product_id.name), '', self._t_rec(m)))
            elif ml.location_dest_id.scrap_location:
                ev.append((ml.date, _('Scrapped'), '', 'bad', None))
        checks_all = self.env['quality.check'].search(self._t_check_domain(lot, product, mls))
        for ch in checks_all.filtered(lambda c: c.quality_state != 'none'):
            ev.append((ch.write_date, _('QC: %s', ch.title or ch.name), ch.quality_state.upper(), 'bad' if ch.quality_state == 'fail' else 'ok', self._t_rec(ch)))
        tickets = self.env['helpdesk.ticket'].search([('lot_id', '=', lot.id)])
        for t in tickets:
            ev.append((t.create_date, _('Ticket: %s', t.name), t.stage_id.name or '', 'bad', self._t_rec(t)))
        cas = self.env['vt.corrective.action'].search([('lot_id', '=', lot.id)]) | tickets.vt_corrective_id
        for c in cas:
            ev.append((c.create_date, _('Corrective action %s', c.name), _('%(n)s failures · %(s)s', n=c.fail_count, s=dict(c._fields['state'].selection).get(c.state)), 'bad', self._t_rec(c)))
        for inv in invoices:
            ev.append((fields.Datetime.to_datetime(inv.invoice_date), _('Invoice %s', inv.name),
                       _('%(a)s %(cur)s · %(s)s', a='{:,.0f}'.format(inv.amount_total), cur=inv.currency_id.name, s=(inv.payment_state or '').replace('_', ' ')), 'ok', self._t_rec(inv)))
        ev = sorted([e for e in ev if e[0]], key=lambda e: e[0], reverse=True)
        timeline = [{'date': self._t_dt(e[0]), 'title': e[1], 'sub': e[2], 'tone': e[3], 'action': e[4]} for e in ev]

        subs = self.env['sale.order'].search([('partner_id', '=', customer.id), ('is_subscription', '=', True)]) if customer else self.env['sale.order']
        open_t = tickets.filtered(lambda t: not t.stage_id.fold)
        end = lot.vt_warranty_end
        return {
            'lot': {'id': lot.id, 'name': lot.name, 'product': product.display_name, 'status': status, 'tone': tone,
                    'kind': _('Serial-tracked unit') if product.tracking == 'serial' else _('Lot-tracked batch'),
                    'bom': mo.bom_id.code or '', 'mo': mo.name or '', 'mo_action': self._t_rec(mo) if mo else None,
                    'customer': customer.name or '', 'customer_action': self._t_rec(customer) if customer else None,
                    'delivered': self._t_dt(out.date) if out else '', 'warranty': self._t_dt(end),
                    'warranty_ok': bool(end and end >= fields.Date.today()), 'lot_action': self._t_rec(lot),
                    'open_tickets': len(open_t), 'quarantine': bool(lot.vt_quarantine),
                    'receipt': ('%s · %s' % (po.partner_id.name, self._t_dt(rdate))) if po else ''},
            'components': comps, 'used_in': used, 'timeline': timeline,
            'cards': {
                'sales': [self._t_pair(_('Sales order'), sale), self._t_pair(_('Invoice'), invoices[:1]),
                          {'k': _('Payment'), 'v': (invoices[:1].payment_state or '—').replace('_', ' ').title(), 'action': None},
                          self._t_pair(_('Subscription / AMC'), subs[:1])],
                'quality': [{'k': _('Quality checks'), 'v': '%s pass / %s fail' % (len(checks_all.filtered(lambda c: c.quality_state == 'pass')), len(checks_all.filtered(lambda c: c.quality_state == 'fail'))),
                             'action': self._t_act('quality.check', [('id', 'in', checks_all.ids)], _('Checks – %s', lot.name)) if checks_all else None},
                            {'k': _('Quarantine'), 'v': _('Held') if lot.vt_quarantine else _('No'), 'action': None},
                            self._t_pair(_('Corrective action'), cas[:1]),
                            self._t_pair(_('Receipt / vendor PO'), po)],
                'service': [{'k': _('Warranty'), 'v': (_('Until %s', self._t_dt(end)) if end else '—'), 'action': None},
                            {'k': _('Tickets'), 'v': _('%(o)s open · %(t)s total', o=len(open_t), t=len(tickets)),
                             'action': self._t_act('helpdesk.ticket', [('id', 'in', tickets.ids)], _('Tickets')) if tickets else None},
                            {'k': _('Customer'), 'v': customer.name or '—', 'action': self._t_rec(customer) if customer else None}],
            },
        }
