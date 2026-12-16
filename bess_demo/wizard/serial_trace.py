from markupsafe import Markup, escape

from odoo import api, fields, models
from odoo.exceptions import UserError

PILL = {'good': '#2e7d32', 'warn': '#b26a00', 'bad': '#c62828', 'muted': '#6b7280'}


def _pill(text, tone='muted'):
    return Markup('<span style="background:%s;color:#fff;border-radius:10px;padding:1px 8px;font-size:12px">%s</span>') % (
        PILL[tone], text)


class VtSerialTrace(models.TransientModel):
    _name = 'vt.serial.trace'
    _description = 'Traceability by Serial'

    serial = fields.Char(string='Serial / Lot number', help='Type a serial or lot number and press Trace.')
    lot_id = fields.Many2one('stock.lot', string='Serial / Lot')
    trace_html = fields.Html(compute='_compute_trace_html', sanitize=False)

    # ------------------------------------------------------------------
    def _open_action(self):
        return {'type': 'ir.actions.act_window', 'name': 'Traceability by Serial', 'res_model': 'vt.serial.trace',
                'res_id': self.id, 'view_mode': 'form', 'target': 'current'}

    def action_trace(self):
        self.ensure_one()
        if self.serial:
            lot = self.env['stock.lot'].search([('name', '=ilike', self.serial.strip())], limit=1)
            if not lot:
                raise UserError('No serial or lot called "%s" was found.' % self.serial)
            self.lot_id = lot
        return self._open_action()

    # ------------------------------------------------------------------
    @api.depends('lot_id')
    def _compute_trace_html(self):
        for rec in self:
            rec.trace_html = rec._build_html() if rec.lot_id else Markup(
                '<p class="text-muted">Type a serial or lot number above and press <b>Trace</b>.</p>')

    def _lot_info(self, lot):
        """The story of one lot: where it came from, QC results, where it went."""
        MoveLine = self.env['stock.move.line']
        Check = self.env['quality.check']
        info = {'lot': lot}
        receipts = MoveLine.search([('lot_id', '=', lot.id), ('picking_id.picking_type_code', '=', 'incoming'),
                                    ('state', '=', 'done')])
        info['receipt'] = receipts[:1].picking_id
        info['checks'] = Check.search([('lot_id', '=', lot.id), ('quality_state', 'in', ('pass', 'fail'))])
        made = MoveLine.search([('lot_id', '=', lot.id), ('move_id.production_id', '!=', False), ('state', '=', 'done')])
        info['production'] = made[:1].move_id.production_id
        subc = MoveLine.search([('lot_id', '=', lot.id), ('picking_id.picking_type_code', '=', 'incoming'),
                                ('picking_id.partner_id', '!=', False), ('move_id.is_subcontract', '=', True)])
        info['subcontract'] = subc[:1].picking_id
        out = MoveLine.search([('lot_id', '=', lot.id), ('picking_id.picking_type_code', '=', 'outgoing'),
                               ('state', '=', 'done')])
        info['delivery'] = out[:1].picking_id
        return info

    def _components(self, production):
        lines = production.move_raw_ids.move_line_ids.filtered('lot_id')
        return [(l.product_id, l.lot_id, l.quantity) for l in lines]

    def _build_html(self):
        self.ensure_one()
        lot = self.lot_id
        info = self._lot_info(lot)
        parts = []
        a = parts.append
        h = lambda t: a(Markup('<h4 style="margin:18px 0 6px;color:#1a3a6b">%s</h4>') % t)
        table = lambda head, rows: a(
            Markup('<table class="table table-sm" style="max-width:1100px"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>') % (
                Markup('').join(Markup('<th>%s</th>') % x for x in head),
                Markup('').join(Markup('<tr>%s</tr>') % Markup('').join(Markup('<td>%s</td>') % ('' if c is False or c is None else c) for c in r) for r in rows)))

        # 1 · identity & warranty
        h('1. This unit')
        warranty = {'na': ('Not delivered yet', 'muted'), 'active': ('In warranty', 'good'), 'expired': ('Out of warranty', 'bad')}[lot.vt_warranty_state]
        table(['Serial / Lot', 'Product', 'Vendor / Source', 'Quarantine', 'Warranty'], [[
            lot.name, lot.product_id.display_name, lot.vt_vendor_id.name or '-',
            _pill('QUARANTINED', 'bad') if lot.vt_quarantine else _pill('Clear', 'good'),
            Markup('%s %s') % (_pill(warranty[0], warranty[1]), lot.vt_warranty_end or '')]])

        # 2 · build
        prod = info['production']
        if prod:
            h('2. How it was built')
            table(['Manufacturing order', 'Status', 'Built on', 'Quantity'],
                  [[prod.name, prod.state, prod.date_finished or prod.date_start, prod.product_qty]])
            rows = []

            def walk(production, depth):
                for comp, comp_lot, qty in self._components(production):
                    ci = self._lot_info(comp_lot)
                    checks = ci['checks']
                    fails = len(checks.filtered(lambda c: c.quality_state == 'fail'))
                    qc = (_pill('%s passed' % len(checks), 'good') if checks and not fails else
                          _pill('%s failed' % fails, 'bad') if fails else _pill('no check', 'muted'))
                    src = ci['receipt']
                    rows.append([Markup('%s%s') % (Markup('&nbsp;&nbsp;&nbsp;&nbsp;') * depth, comp.display_name),
                                 comp_lot.name, qty, comp_lot.vt_vendor_id.name or (ci['subcontract'].partner_id.name if ci['subcontract'] else '-'),
                                 (src.name if src else '-'), src.origin if src else '-', qc,
                                 _pill('QUARANTINED', 'bad') if comp_lot.vt_quarantine else ''])
                    if ci['production'] and depth < 4:
                        walk(ci['production'], depth + 1)
            walk(prod, 0)
            h('3. Parts used (chip lot → PCB batch → vendor)')
            table(['Part', 'Lot / Serial', 'Qty', 'Vendor', 'Receipt', 'Purchase order', 'Incoming QC', 'Flag'], rows or [['No tracked parts consumed', '', '', '', '', '', '', '']])
            checks = self.env['quality.check'].search([('production_id', '=', prod.id), ('quality_state', 'in', ('pass', 'fail'))])
            if checks:
                h('4. Tests done during assembly')
                table(['Test', 'Result', 'Measured', 'When'], [[
                    c.title or c.name, _pill('Pass', 'good') if c.quality_state == 'pass' else _pill('Fail', 'bad'),
                    c.measure or '', c.control_date] for c in checks])

        # 5 · delivery
        dl = info['delivery']
        h('5. Where it went')
        if dl:
            so = dl.sale_id
            invs = so.invoice_ids.filtered(lambda i: i.state == 'posted') if so else self.env['account.move']
            table(['Delivery', 'Customer', 'Delivered on', 'Carrier / tracking', 'Sale order', 'Invoice'], [[
                dl.name, dl.partner_id.name, dl.date_done, '%s %s' % (dl.carrier_id.name or '', dl.carrier_tracking_ref or ''),
                so.name if so else '-', ', '.join(invs.mapped('name')) or '-']])
        else:
            a(Markup('<p class="text-muted">Not delivered yet.</p>'))

        # 6 · after-sales
        tickets = self.env['helpdesk.ticket'].search([('lot_id', '=', lot.id)])
        if tickets:
            h('6. After-sales history')
            table(['Ticket', 'Subject', 'Failed part', 'Stage', 'Warranty'], [[
                t.ticket_ref or t.id, t.name, t.vt_failed_part_id.display_name or '-', t.stage_id.name,
                dict(t._fields['vt_warranty_state'].selection).get(t.vt_warranty_state, '')] for t in tickets])

        # reverse trace: this lot is a part used in other units
        used = self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('move_id.raw_material_production_id', '!=', False), ('state', '=', 'done')])
        if used:
            h('7. This lot was used in')
            rows = []
            for mo in used.move_id.raw_material_production_id:
                for fin in mo.move_finished_ids.move_line_ids.filtered('lot_id'):
                    fi = self._lot_info(fin.lot_id)
                    rows.append([mo.name, fin.product_id.display_name, fin.lot_id.name,
                                 fin.lot_id.vt_customer_id.name or (fi['delivery'].partner_id.name if fi['delivery'] else 'in stock')])
            table(['Manufacturing order', 'Finished product', 'Serial', 'Customer'], rows)

        actions = self.env['vt.corrective.action'].search([('lot_id', '=', lot.id)])
        if actions:
            h('8. Corrective actions')
            table(['Reference', 'Part', 'Failures', 'State'], [[x.name, x.product_id.display_name, x.fail_count, x.state] for x in actions])
        return Markup('').join(parts)
