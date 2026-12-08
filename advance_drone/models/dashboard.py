from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import AccessError

from .group import GROUP, in_group


def inr(value):
    value = value or 0.0
    if abs(value) >= 1e7:
        return '₹%.2f Cr' % (value / 1e7)
    if abs(value) >= 1e5:
        return '₹%.2f L' % (value / 1e5)
    return '₹{:,.0f}'.format(value)


def pct(part, whole):
    return round(part * 100.0 / whole, 1) if whole else 0.0


class AccelDashboard(models.AbstractModel):
    """Data engine behind every Advance Drone dashboard.

    Each dashboard is a method `_d_<key>` returning KPI tiles and blocks. Every tile, bar and row carries an
    `action` (a normal window action) so a click always opens the exact records behind the number.
    """
    _name = 'accel.dashboard'
    _description = 'Advance Drone Dashboards'

    META = {
        'mgmt': ('Management dashboard', 'Management', 'Everything at a glance – every number opens its records',
                 [GROUP]),
        'sales': ('Tender pipeline and orders', 'Sales, CRM & Tenders', 'Tenders, quotations and confirmed orders',
                  [GROUP]),
        'purchase': ('Best price, on time, from qualified vendors', 'Purchase & Vendors',
                     'RFQs, approvals, price comparison and vendor performance', [GROUP]),
        'stores': ('Stock, transfers and reorder alerts', 'Stores & Inventory',
                   'Stock, transfers and reorder alerts across warehouses', [GROUP]),
        'production': ('Shop floor and manufacturing orders', 'Production', 'MOs, work centers and labour hours',
                       [GROUP]),
        'quality': ('Checks, failures and decisions', 'Quality', 'Failed checks, REWORK / SCRAP / REUSE decisions',
                    [GROUP]),
        'rnd': ('Prototype cost, design changes and test evidence', 'R&D, Engineering & Test',
                'R&D spend per product, ECOs, flight tests, certificates', [GROUP]),
        'service': ('Keep every delivered unit flying', 'After-sales, AMC & Warranty',
                    'AMC visits, tickets tied to serials and recurring failures', [GROUP]),
        'finance': ('Cash, GST and compliance', 'Finance', 'Receivables, payables, GST, TDS and bank',
                    [GROUP]),
        'hr': ('Attendance, payroll, hiring and training', 'People & HR', 'Headcount, labour hours, payroll, training gaps',
               [GROUP]),
    }

    # ------------------------------------------------------------------ helpers
    def _act(self, model, domain=None, name=None, res_id=None, views=None, context=None):
        return {'type': 'ir.actions.act_window', 'res_model': model, 'name': name or self.env[model]._description,
                'domain': domain or [], 'res_id': res_id or False,
                'views': views or ([[False, 'form']] if res_id else [[False, 'list'], [False, 'form']]),
                'context': context or {}, 'target': 'current'}

    def _rec(self, rec, name=None):
        return self._act(rec._name, res_id=rec.id, name=name or rec.display_name)

    def _xml(self, xmlid):
        return {'xmlid': xmlid}

    def _kpi(self, label, value, sub='', tone='n', action=None):
        return {'label': label, 'value': value, 'sub': sub, 'tone': tone, 'action': action}

    def _period_start(self, period):
        today = fields.Date.today()
        if period == 'month':
            return today.replace(day=1)
        if period == 'quarter':
            return today.replace(month=3 * ((today.month - 1) // 3) + 1, day=1)
        if period == 'year':
            return today.replace(month=1, day=1)
        return None

    def _safe(self, fn, *args):
        try:
            return fn(*args)
        except AccessError:
            return None

    def _bars(self, title, sub, rows, fmt='num', weight=1, note=None):
        top = max([abs(r['value']) for r in rows] + [1])
        for r in rows:
            r['pct'] = max(round(abs(r['value']) * 100 / top), 2) if r['value'] else 0
            r['text'] = r.get('text') or (inr(r['value']) if fmt == 'inr' else ('%g' % round(r['value'], 1)))
        return {'type': 'bars', 'title': title, 'sub': sub, 'rows': rows, 'weight': weight, 'note': note}

    def _tbl(self, title, sub, cols, rows, weight=1, note=None, empty='Nothing to show'):
        return {'type': 'table', 'title': title, 'sub': sub, 'cols': cols, 'rows': rows, 'weight': weight,
                'note': note, 'empty': empty}

    def _donut(self, title, sub, center, parts, weight=1):
        total = sum(p['value'] for p in parts) or 1
        acc = 0.0
        stops = []
        for p in parts:
            start = acc
            acc += p['value'] * 100.0 / total
            stops.append('%s %.2f%% %.2f%%' % (p['color'], start, acc))
        return {'type': 'donut', 'title': title, 'sub': sub, 'center': center, 'parts': parts, 'weight': weight,
                'gradient': 'conic-gradient(%s)' % ', '.join(stops) if parts and sum(p['value'] for p in parts) else
                'conic-gradient(#e3e8f2 0 100%)'}

    def _alerts(self, title, sub, items, weight=1):
        return {'type': 'alerts', 'title': title, 'sub': sub, 'items': items, 'weight': weight}

    def _cell(self, text, badge=None):
        return {'t': text if text not in (False, None) else '', 'b': badge}

    def _dt(self, value, fmt='%d %b %Y'):
        return value.strftime(fmt) if value else ''

    # ------------------------------------------------------------------ entry point
    def _accel_check_access(self):
        if not in_group(self.env):
            raise AccessError(_('The Advance Drone dashboards are only for the group "Advance Drone / Administrator".'))

    @api.model
    def get_data(self, key, period='month', mine=False):
        self._accel_check_access()
        if key not in self.META:
            return {'error': 'Unknown dashboard'}
        title, eyebrow, sub, _groups = self.META[key]
        p = self._period_start(period)
        c = {'p': p, 'mine': mine, 'period': period}
        data = getattr(self, '_d_' + key)(c)
        rows = [[b for b in row if b] for row in data.get('rows', [])]
        user = self.env.user
        emp = user.employee_id
        return {
            'key': key, 'title': title, 'eyebrow': eyebrow,
            'subtitle': '%s · %s' % (user.name, (emp.job_title or '').strip() or 'User'),
            'note': sub, 'date': fields.Date.today().strftime('%d %b %Y'),
            'period': period, 'mine': mine, 'can_mine': data.get('can_mine', False),
            'kpis': [k for k in data.get('kpis', []) if k], 'rows': [r for r in rows if r],
        }

    # ------------------------------------------------------------------ shared blocks
    def _b_pipeline(self, c, weight=1):
        Lead = self.env['crm.lead']
        dom = [('type', '=', 'opportunity'), ('active', '=', True)]
        rows = []
        for stage, rev in Lead._read_group(dom, ['stage_id'], ['expected_revenue:sum']):
            rows.append({'label': stage.name, 'value': rev, 'action': self._act(
                'crm.lead', dom + [('stage_id', '=', stage.id)], _('Pipeline – %s', stage.name))})
        return self._bars(_('CRM pipeline by stage'), _('Expected revenue'), rows, 'inr', weight)

    def _b_rnd_bars(self, c, weight=1):
        S = self.env['accel.rnd.spend']
        dom = [('date', '>=', c['p'])] if c['p'] else []
        rows = [{'label': t.name, 'value': a, 'action': self._act(
            'accel.rnd.spend', dom + [('product_tmpl_id', '=', t.id)], _('R&D spend – %s', t.name),
            views=[[False, 'pivot'], [False, 'list']])} for t, a in S._read_group(dom, ['product_tmpl_id'], ['amount:sum'])]
        rows.sort(key=lambda r: -r['value'])
        return self._bars(_('R&D spend per product'), _('Purchases, timesheets, test costs'), rows, 'inr', weight)

    def _b_rnd_type(self, c, weight=1):
        S = self.env['accel.rnd.spend']
        sel = dict(S._fields['cost_type'].selection)
        colors = {'purchase': '#f59e0b', 'timesheet': '#4338ca', 'test': '#0e7490', 'other': '#94a3b8'}
        dom = [('date', '>=', c['p'])] if c['p'] else []
        parts = [{'label': sel.get(k, 'Other'), 'value': a, 'text': inr(a), 'color': colors.get(k, '#94a3b8'),
                  'action': self._act('accel.rnd.spend', dom + [('cost_type', '=', k)], sel.get(k, 'R&D spend'))}
                 for k, a in S._read_group(dom, ['cost_type'], ['amount:sum'])]
        return self._donut(_('R&D spend by type'), _('Where the money went'), inr(sum(p['value'] for p in parts)), parts, weight)

    def _b_stock_wh(self, c, weight=1):
        Q = self.env['stock.quant']
        dom = [('location_id.usage', '=', 'internal')]
        rows = [{'label': w.name or '—', 'value': v, 'action': self._act(
            'stock.quant', dom + [('warehouse_id', '=', w.id)], _('Stock – %s', w.name))}
            for w, v in Q._read_group(dom, ['warehouse_id'], ['value:sum'])]
        return self._bars(_('Stock value by warehouse'), _('Internal locations'), rows, 'inr', weight)

    def _b_quality_donut(self, c, weight=1):
        D = self.env['accel.qc.disposition']
        sel = dict(D._fields['decision'].selection)
        col = {'rework': '#0e7490', 'reuse': '#f59e0b', 'scrap': '#c62828'}
        parts = [{'label': sel[k], 'value': n, 'text': str(n), 'color': col[k],
                  'action': self._act('accel.qc.disposition', [('decision', '=', k)], sel[k])}
                 for k, n in D._read_group([('decision', '!=', False)], ['decision'], ['__count'])]
        rate = self._quality_rate()
        return self._donut(_('Failure disposition'), _('Rework / Scrap / Reuse'), '%.1f%%' % rate[2], parts, weight)

    def _quality_rate(self):
        Check = self.env['quality.check']
        done = Check.search_count([('quality_state', '!=', 'none')])
        failed = Check.search_count([('quality_state', '=', 'fail')])
        return done, failed, pct(failed, done)

    def _b_mo_status(self, c, weight=1):
        MO = self.env['mrp.production']
        sel = dict(MO._fields['state'].selection)
        rows = [{'label': sel[s], 'value': n, 'action': self._act('mrp.production', [('state', '=', s)], _('MOs – %s', sel[s]))}
                for s, n in MO._read_group([], ['state'], ['__count'])]
        return self._bars(_('Manufacturing orders'), _('By status'), rows, 'num', weight)

    def _fin_numbers(self):
        Move = self.env['account.move']
        open_states = ('not_paid', 'partial')
        rec_dom = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', open_states)]
        pay_dom = [('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', open_states)]
        rec = sum(Move.search(rec_dom).mapped('amount_residual_signed'))
        pay = -sum(Move.search(pay_dom).mapped('amount_residual_signed'))
        today = fields.Date.today()
        overdue_dom = rec_dom + [('invoice_date_due', '<', today)]
        overdue = sum(Move.search(overdue_dom).mapped('amount_residual_signed'))
        cash = sum(self.env['account.move.line'].search([
            ('parent_state', '=', 'posted'), ('account_id.account_type', '=', 'asset_cash')]).mapped('balance'))
        return rec_dom, pay_dom, overdue_dom, rec, pay, overdue, cash

    def _b_fin_bars(self, c, weight=1):
        rec_dom, pay_dom, _od, rec, pay, _o, cash = self._fin_numbers()
        rows = [{'label': _('Receivable'), 'value': rec, 'action': self._act('account.move', rec_dom, _('Open customer invoices'))},
                {'label': _('Payable'), 'value': pay, 'action': self._act('account.move', pay_dom, _('Open vendor bills'))},
                {'label': _('Cash & bank'), 'value': cash, 'action': self._act(
                    'account.move.line', [('parent_state', '=', 'posted'), ('account_id.account_type', '=', 'asset_cash')],
                    _('Cash & bank entries'))}]
        return self._bars(_('Receivable · Payable · Cash'), _('Company-wide'), rows, 'inr', weight)

    def _b_vendor_perf(self, c, weight=1):
        picks = self.env['stock.picking'].search([
            ('picking_type_code', '=', 'incoming'), ('state', '=', 'done'), ('purchase_id', '!=', False),
            ('scheduled_date', '!=', False), ('date_done', '!=', False)])
        stat = {}
        for p in picks:
            r = stat.setdefault(p.partner_id, {'n': 0, 'late': 0})
            r['n'] += 1
            r['late'] += 1 if (p.date_done - p.scheduled_date).total_seconds() > 86400 else 0
        rows = []
        for partner, r in sorted(stat.items(), key=lambda x: -x[1]['n'])[:8]:
            quoted = self.env['accel.vendor.price'].search([('partner_id', '=', partner.id)])
            lead = sum(quoted.mapped('delay')) / len(quoted) if quoted else 0
            ontime = 100 - pct(r['late'], r['n'])
            rows.append({'cells': [self._cell(partner.name), self._cell('%d d' % lead), self._cell(r['n']),
                                   self._cell('%d%%' % ontime, 'ok' if ontime >= 80 else 'warn' if ontime >= 50 else 'bad'),
                                   self._cell('%.1f' % (partner.accel_supplier_rating or 0))],
                         'action': self._rec(partner)})
        return self._tbl(_('Vendor delivery performance'), _('Quoted lead time vs actual receipts'),
                           [_('Vendor'), _('Quoted lead'), _('Receipts'), _('On-time'), _('Rating')], rows, weight)

    def _b_attention(self, c, weight=1):
        items = []
        PO = self.env['purchase.order']
        for po in PO.search([('state', '=', 'to approve')], limit=4):
            items.append({'text': _('Purchase order %(n)s · %(v)s · %(a)s awaiting approval', n=po.name, v=po.partner_id.name,
                                    a=inr(po.amount_total)), 'tone': 'warn', 'action': self._rec(po)})
        for ca in self.env['accel.corrective.action'].search([('state', '!=', 'closed')], limit=3):
            items.append({'text': _('%(r)s · %(n)s', r=ca.reference, n=ca.name), 'tone': 'bad', 'action': self._rec(ca)})
        for eco in self.env['mrp.eco'].search([('state', '=', 'progress')], limit=3):
            wait = eco.approval_ids.filtered(lambda a: a.status == 'none' and not a.is_closed)
            items.append({'text': _('ECO %(n)s – %(w)s', n=eco.name, w=_('waiting for approval') if wait else _('in progress')),
                          'tone': 'warn', 'action': self._rec(eco)})
        for d in self.env['accel.qc.disposition'].search([('state', '=', 'draft')], limit=3):
            items.append({'text': _('Failed check %s awaiting QC decision', d.name), 'tone': 'bad', 'action': self._rec(d)})
        return self._alerts(_('Needs attention'), _('Approvals and flags waiting on management'), items, weight)

    # ------------------------------------------------------------------ MANAGEMENT
    def _d_mgmt(self, c):
        p = c['p']
        Tender, SO, Task = self.env['accel.tender'], self.env['sale.order'], self.env['project.task']
        play_dom = [('state', 'in', ('bid', 'trial'))]
        play = sum(Tender.search(play_dom).mapped('estimated_value'))
        so_dom = [('state', 'in', ('sale', 'done'))] + ([('date_order', '>=', p)] if p else [])
        so_total = sum(SO.search(so_dom).mapped('amount_total'))
        spend_dom = [('date', '>=', p)] if p else []
        spend = sum(r.amount for r in self.env['accel.rnd.spend'].search(spend_dom))
        done, failed, rate = self._quality_rate()
        rec_dom, pay_dom, od_dom, rec, pay, overdue, cash = self._fin_numbers()
        today = fields.Date.today()
        amc_dom = [('accel_amc_contract_id', '!=', False), ('state', 'not in', ('1_done', '1_canceled')),
                   ('date_deadline', '<=', fields.Datetime.to_datetime(today + timedelta(days=60)))]
        tn = Tender.read_group([], ['state'], ['state'])
        won = sum(r['state_count'] for r in tn if r['state'] == 'won')
        lost = sum(r['state_count'] for r in tn if r['state'] == 'lost')
        return {
            'kpis': [
                self._kpi(_('Tender value in play'), inr(play), _('%s tenders open', Tender.search_count(
                    [('state', 'in', ('draft', 'bid', 'trial'))])), 'n', self._act('accel.tender', play_dom, _('Tenders in play'))),
                self._kpi(_('Confirmed orders'), inr(so_total), _('%s orders', SO.search_count(so_dom)), 'g',
                          self._act('sale.order', so_dom, _('Confirmed orders'))),
                self._kpi(_('Total R&D spend'), inr(spend), '', 'n', self._act(
                    'accel.rnd.spend', spend_dom, _('R&D spend'), views=[[False, 'pivot'], [False, 'list']])),
                self._kpi(_('Quality failure rate'), '%.1f%%' % rate, _('%(f)s of %(d)s checks failed', f=failed, d=done),
                          'r' if failed else 'g', self._act('quality.check', [('quality_state', '=', 'fail')], _('Failed checks'))),
                self._kpi(_('Receivables'), inr(rec), _('%s overdue', inr(overdue)), 'r' if overdue else 'g',
                          self._act('account.move', rec_dom, _('Open customer invoices'))),
                self._kpi(_('AMC visits due (60 days)'), Task.search_count(amc_dom),
                          _('%s scheduled in total', Task.search_count([('accel_amc_contract_id', '!=', False),
                                                                        ('state', 'not in', ('1_done', '1_canceled'))])),
                          'n', self._act('project.task', amc_dom, _('AMC visits due'))),
            ],
            'rows': [
                [self._safe(self._b_pipeline, c), self._safe(self._b_rnd_bars, c), self._safe(self._b_stock_wh, c)],
                [self._safe(self._b_quality_donut, c), self._safe(self._b_mo_status, c), self._safe(self._b_fin_bars, c)],
                [self._safe(self._b_vendor_perf, c, 7), self._safe(self._b_attention, c, 5)],
            ],
        }

    # ------------------------------------------------------------------ SALES
    def _d_sales(self, c):
        T, SO = self.env['accel.tender'], self.env['sale.order']
        mine = [('user_id', '=', self.env.uid)] if c['mine'] else []
        sel = dict(T._fields['state'].selection)
        openst = ('draft', 'bid', 'trial')
        tenders = T.search(mine, order='submission_date desc, id desc')
        bad = {'won': 'ok', 'lost': 'bad', 'trial': 'info', 'bid': 'info', 'draft': 'mute'}
        trial_bad = {'passed': 'ok', 'failed': 'bad', 'pending': 'warn'}
        rows = [{'cells': [self._cell(t.tender_number), self._cell(t.partner_id.name), self._cell(inr(t.emd_amount)),
                           self._cell(self._dt(t.submission_date)),
                           self._cell(dict(T._fields['trial_result'].selection)[t.trial_result], trial_bad[t.trial_result]),
                           self._cell(sel[t.state], bad[t.state])], 'action': self._rec(t)} for t in tenders[:8]]
        emd = sum(T.search(mine + [('state', 'in', openst), ('emd_status', '=', 'paid')]).mapped('emd_amount'))
        won = T.search_count(mine + [('state', '=', 'won')])
        lost = T.search_count(mine + [('state', '=', 'lost')])
        so_dom = [('state', 'in', ('sale', 'done'))] + ([('date_order', '>=', c['p'])] if c['p'] else [])
        quote_dom = [('state', 'in', ('draft', 'sent'))]
        quotes = SO.search(quote_dom, order='id desc', limit=6)
        by_cust = [{'label': pt.name, 'value': v, 'action': self._act('sale.order', so_dom + [('partner_id', '=', pt.id)],
                                                                      _('Orders – %s', pt.name))}
                   for pt, v in SO._read_group(so_dom, ['partner_id'], ['amount_total:sum'])]
        by_cust.sort(key=lambda r: -r['value'])
        return {
            'can_mine': True,
            'kpis': [
                self._kpi(_('Open tenders'), T.search_count(mine + [('state', 'in', openst)]),
                          _('%s in trial', T.search_count(mine + [('state', '=', 'trial')])), 'n',
                          self._act('accel.tender', mine + [('state', 'in', openst)], _('Open tenders'))),
                self._kpi(_('Value in play'), inr(sum(T.search(mine + [('state', 'in', ('bid', 'trial'))]).mapped('estimated_value'))),
                          _('bid and trial stages'), 'n', self._act('accel.tender', mine + [('state', 'in', ('bid', 'trial'))],
                                                                    _('Tenders in play'))),
                self._kpi(_('EMD locked'), inr(emd), _('paid, not yet refunded'), 'n',
                          self._act('accel.tender', mine + [('emd_status', '=', 'paid')], _('EMD paid'))),
                self._kpi(_('Win rate'), '%d%%' % pct(won, won + lost), _('%(w)s won · %(l)s lost', w=won, l=lost), 'g',
                          self._act('accel.tender', mine + [('state', 'in', ('won', 'lost'))], _('Decided tenders'))),
                self._kpi(_('Confirmed orders'), inr(sum(SO.search(so_dom).mapped('amount_total'))), '', 'g',
                          self._act('sale.order', so_dom, _('Confirmed orders'))),
            ],
            'rows': [
                [self._tbl(_('Tender tracker'), _('Bid → one trial unit → order'),
                             [_('Tender'), _('Department'), _('EMD'), _('Submitted'), _('Trial'), _('Status')], rows, 7),
                 self._safe(self._b_pipeline, c, 5)],
                [self._tbl(_('Quotations waiting'), _('Sent but not confirmed'), [_('Quote'), _('Customer'), _('Value'), _('Valid till')],
                             [{'cells': [self._cell(q.name), self._cell(q.partner_id.name), self._cell(inr(q.amount_total)),
                                         self._cell(self._dt(q.validity_date))], 'action': self._rec(q)} for q in quotes], 6,
                             empty=_('No quotations waiting')),
                 self._bars(_('Orders by customer'), _('Confirmed order value'), by_cust[:6], 'inr', 6)],
            ],
        }

    # ------------------------------------------------------------------ PURCHASE
    def _d_purchase(self, c):
        PO, VP, Q = self.env['purchase.order'], self.env['accel.vendor.price'], self.env['accel.supplier.qualification']
        rfq_dom = [('state', 'in', ('draft', 'sent'))]
        appr_dom = [('state', '=', 'to approve')]
        open_po = PO.search([('state', '=', 'purchase')])
        partner = self.env['res.partner']
        qualified = partner.search_count([('accel_supplier_status', '=', 'qualified')])
        vendors = partner.search_count([('supplier_rank', '>', 0)])
        # price comparison: products with the most quotes
        comp = []
        for tmpl, n, best in VP._read_group([], ['product_tmpl_id'], ['__count', 'price_inr:min']):
            comp.append((n, tmpl, best))
        comp.sort(key=lambda x: -x[0])
        price_rows = []
        for n, tmpl, best in comp[:6]:
            lines = VP.search([('product_tmpl_id', '=', tmpl.id)], order='price_inr')
            hi = max(lines.mapped('price_inr'))
            price_rows.append({'cells': [self._cell(tmpl.name), self._cell(lines[0].partner_id.name, 'ok'), self._cell(inr(best)),
                                         self._cell('%d d' % lines[0].delay), self._cell(n), self._cell(inr(hi - best))],
                               'action': self._act('accel.vendor.price', [('product_tmpl_id', '=', tmpl.id)],
                                                   _('Price comparison – %s', tmpl.name))})
        quals = Q.search([], order='overall_score desc', limit=7)
        qbadge = {'qualified': 'ok', 'evaluation': 'warn', 'conditional': 'warn', 'disqualified': 'bad'}
        qsel = dict(Q._fields['state'].selection)
        alerts = [{'text': _('%(n)s · %(v)s · %(a)s – waiting for Management approval', n=po.name, v=po.partner_id.name,
                             a=inr(po.amount_total)), 'tone': 'warn', 'action': self._rec(po)} for po in PO.search(appr_dom)]
        low = self.env['stock.warehouse.orderpoint'].search([]).filtered(lambda o: o.qty_forecast < o.product_min_qty)
        if low:
            alerts.append({'text': _('%s items below reorder minimum – create RFQs', len(low)), 'tone': 'bad',
                           'action': self._act('stock.warehouse.orderpoint', [('id', 'in', low.ids)], _('Reorder alerts'))})
        return {
            'kpis': [
                self._kpi(_('RFQs open'), PO.search_count(rfq_dom), '', 'n', self._act('purchase.order', rfq_dom, _('RFQs'))),
                self._kpi(_('Waiting MD approval'), PO.search_count(appr_dom), _('orders above ₹1 L'),
                          'r' if PO.search_count(appr_dom) else 'g', self._act('purchase.order', appr_dom, _('Waiting approval'))),
                self._kpi(_('Open PO value'), inr(sum(open_po.mapped('amount_total'))), _('%s orders', len(open_po)), 'n',
                          self._act('purchase.order', [('state', '=', 'purchase')], _('Open purchase orders'))),
                self._kpi(_('Vendors qualified'), '%s / %s' % (qualified, vendors), _('%s new / under evaluation',
                                                                                       partner.search_count([('accel_supplier_status', 'in', ('new', 'evaluation'))])),
                          'n', self._act('accel.supplier.qualification', [], _('Supplier qualification'))),
                self._kpi(_('Quotes on file'), VP.search_count([]), _('across %s components', len(comp)), 'n',
                          self._act('accel.vendor.price', [], _('Vendor price comparison'), context={'search_default_g_prod': 1})),
            ],
            'rows': [
                [self._tbl(_('Price comparison – best price per component'), _('Converted to ₹ · click a row for all vendors'),
                             [_('Component'), _('Best vendor'), _('Best price'), _('Lead'), _('Quotes'), _('Saving vs highest')],
                             price_rows, 7),
                 self._safe(self._b_vendor_perf, c, 5)],
                [self._tbl(_('Supplier qualification'), _('Status and score'), [_('Vendor'), _('Score'), _('Status')],
                             [{'cells': [self._cell(q.partner_id.name), self._cell('%.1f' % q.overall_score),
                                         self._cell(qsel[q.state], qbadge[q.state])], 'action': self._rec(q)} for q in quals], 6),
                 self._alerts(_('Waiting on you'), _('Next actions'), alerts, 6)],
            ],
        }

    # ------------------------------------------------------------------ STORES
    def _d_stores(self, c):
        Q, Pick = self.env['stock.quant'], self.env['stock.picking']
        qdom = [('location_id.usage', '=', 'internal')]
        value = sum(r for _l, r in Q._read_group(qdom, ['warehouse_id'], ['value:sum']))
        ops = self.env['stock.warehouse.orderpoint'].search([])
        low = ops.filtered(lambda o: o.qty_forecast < o.product_min_qty)
        low_rows = [{'cells': [self._cell(o.product_id.display_name), self._cell('%g' % o.qty_forecast, 'bad' if o.qty_forecast <= 0 else 'warn'),
                               self._cell('%g' % o.product_min_qty), self._cell('%g' % o.qty_to_order)],
                     'action': self._rec(o)} for o in low[:8]]
        loc_rows = [{'label': l.name, 'value': v, 'action': self._act('stock.quant', qdom + [('location_id', '=', l.id)],
                                                                      _('Stock – %s', l.display_name))}
                    for l, v in Q._read_group(qdom, ['location_id'], ['value:sum'])]
        loc_rows.sort(key=lambda r: -r['value'])
        recv_dom = [('picking_type_code', '=', 'incoming'), ('state', 'in', ('assigned', 'confirmed', 'waiting'))]
        int_dom = [('picking_type_code', '=', 'internal'), ('state', 'not in', ('done', 'cancel'))]
        recent = Pick.search([], order='date_done desc, id desc', limit=7)
        pk_sel = dict(Pick._fields['state'].selection)
        pk_bad = {'done': 'ok', 'assigned': 'info', 'confirmed': 'warn', 'waiting': 'warn', 'draft': 'mute', 'cancel': 'bad'}
        tmpls = self.env['product.template'].search([('is_storable', '=', True)])
        ser = len(tmpls.filtered(lambda t: t.tracking == 'serial'))
        serials = Q.search_count(qdom + [('lot_id', '!=', False), ('quantity', '>', 0)])
        return {
            'kpis': [
                self._kpi(_('Stock value'), inr(value), _('internal locations'), 'n', self._act('stock.quant', qdom, _('Stock on hand'))),
                self._kpi(_('Reorder alerts'), len(low), _('below minimum'), 'r' if low else 'g',
                          self._act('stock.warehouse.orderpoint', [('id', 'in', low.ids)], _('Reorder alerts'))),
                self._kpi(_('Receipts to process'), Pick.search_count(recv_dom), '', 'n', self._act('stock.picking', recv_dom, _('Receipts'))),
                self._kpi(_('Transfers in progress'), Pick.search_count(int_dom), _('internal'), 'n',
                          self._act('stock.picking', int_dom, _('Internal transfers'))),
                self._kpi(_('Serial units in stock'), serials, _('high-value parts and units'), 'n',
                          self._act('stock.quant', qdom + [('lot_id', '!=', False), ('quantity', '>', 0)], _('Serial-tracked stock'))),
            ],
            'rows': [
                [self._tbl(_('Reorder alerts'), _('Forecast below minimum · click to create the RFQ'),
                             [_('Product'), _('Forecast'), _('Min'), _('To order')], low_rows, 7, empty=_('No reorder alerts')),
                 self._bars(_('Stock by location'), _('Value'), loc_rows, 'inr', 5)],
                [self._tbl(_('Latest transfers'), _('Receipts, WH-1 → WH-2 transfers, deliveries'),
                             [_('Reference'), _('Type'), _('Partner'), _('Status')],
                             [{'cells': [self._cell(p.name), self._cell(p.picking_type_id.name), self._cell(p.partner_id.name),
                                         self._cell(pk_sel[p.state], pk_bad[p.state])], 'action': self._rec(p)} for p in recent], 7),
                 self._donut(_('Serial-tracked vs consumable'), _('How stock is controlled'), '%d%%' % pct(ser, len(tmpls)),
                             [{'label': _('Serialized products'), 'value': ser, 'text': str(ser), 'color': '#0f766e',
                               'action': self._act('product.template', [('is_storable', '=', True), ('tracking', '=', 'serial')], _('Serialized products'))},
                              {'label': _('Consumables'), 'value': len(tmpls) - ser, 'text': str(len(tmpls) - ser), 'color': '#bfe3dd',
                               'action': self._act('product.template', [('is_storable', '=', True), ('tracking', '!=', 'serial')], _('Consumable products'))}], 5)],
            ],
        }

    # ------------------------------------------------------------------ PRODUCTION
    def _d_production(self, c):
        MO, WO = self.env['mrp.production'], self.env['mrp.workorder']
        prod = self.env['mrp.workcenter.productivity']
        sel = dict(MO._fields['state'].selection)
        bad = {'done': 'ok', 'progress': 'info', 'confirmed': 'warn', 'to_close': 'info', 'draft': 'mute', 'cancel': 'bad'}
        mos = MO.search([], order='id desc', limit=8)
        active = [('state', 'in', ('confirmed', 'progress', 'to_close'))]
        built = MO.search([('state', '=', 'done'), ('accel_is_rework', '=', False)])
        pdom = [('date_start', '>=', fields.Datetime.to_datetime(c['p']))] if c['p'] else []
        hours = sum(prod.search(pdom).mapped('duration')) / 60.0
        wc_rows = [{'label': w.name, 'value': d / 60.0, 'text': '%.0f h' % (d / 60.0), 'action': self._act(
            'mrp.workorder', [('workcenter_id', '=', w.id)], _('Work orders – %s', w.name))}
            for w, d in prod._read_group(pdom, ['workcenter_id'], ['duration:sum'])]
        wc_rows.sort(key=lambda r: -r['value'])
        short = []
        for mo in MO.search(active):
            miss = mo.move_raw_ids.filtered(lambda m: m.state not in ('assigned', 'done', 'cancel') and m.product_uom_qty > m.quantity)
            if miss:
                short.append({'text': _('%(m)s waiting for %(p)s', m=mo.name, p=', '.join(miss.mapped('product_id.name')[:3])),
                              'tone': 'bad', 'action': self._rec(mo)})
        wos = WO.search([('state', 'in', ('ready', 'progress', 'pending', 'waiting'))], limit=6)
        wsel = dict(WO._fields['state'].selection)
        return {
            'kpis': [
                self._kpi(_('MOs in progress'), MO.search_count(active), '', 'n', self._act('mrp.production', active, _('Open MOs'))),
                self._kpi(_('Units built'), int(sum(built.mapped('product_qty'))), _('%s manufacturing orders done', len(built)), 'g',
                          self._act('mrp.production', [('state', '=', 'done'), ('accel_is_rework', '=', False)], _('Completed MOs'))),
                self._kpi(_('Work orders running'), WO.search_count([('state', '=', 'progress')]), '', 'n',
                          self._act('mrp.workorder', [('state', '=', 'progress')], _('Running work orders'))),
                self._kpi(_('Labour hours'), '%.0f h' % hours, _('booked on work centers'), 'n',
                          self._act('mrp.workcenter.productivity', pdom, _('Time tracking'))),
                self._kpi(_('Rework orders'), MO.search_count([('accel_is_rework', '=', True)]), _('from QC failures'), 'n',
                          self._act('mrp.production', [('accel_is_rework', '=', True)], _('Rework orders'))),
            ],
            'rows': [
                [self._tbl(_('Manufacturing orders'), _('Latest first · sub-assemblies then the drone'),
                             [_('MO'), _('Product'), _('BOM'), _('Serial'), _('Status')],
                             [{'cells': [self._cell(m.name), self._cell(m.product_id.display_name), self._cell(m.bom_id.code or 'Rework'),
                                         self._cell(m.lot_producing_id.name), self._cell(sel[m.state], bad[m.state])],
                               'action': self._rec(m)} for m in mos], 7),
                 self._bars(_('Work center load'), _('Hours booked'), wc_rows, 'num', 5)],
                [self._alerts(_('Component shortages'), _('Blocking open MOs'), short or [{'text': _('No shortages'), 'tone': 'ok', 'action': None}], 5),
                 self._tbl(_('Work orders on the floor'), _('What operators see on the tablet'), [_('Work order'), _('Center'), _('Status')],
                             [{'cells': [self._cell('%s – %s' % (w.production_id.name, w.name)), self._cell(w.workcenter_id.name),
                                         self._cell(wsel[w.state], 'info')], 'action': self._rec(w)} for w in wos], 7,
                             empty=_('No open work orders'))],
            ],
        }

    # ------------------------------------------------------------------ QUALITY
    def _d_quality(self, c):
        D, Check = self.env['accel.qc.disposition'], self.env['quality.check']
        done, failed, rate = self._quality_rate()
        decided = D.search_count([('decision', '!=', False)])
        rework = D.search_count([('decision', '=', 'rework')])
        rechecked = D.search_count([('recheck_state', '=', 'pass')])
        rework_total = D.search_count([('decision', '=', 'rework')])
        sel = dict(D._fields['decision'].selection)
        bsel = {'rework': 'info', 'scrap': 'bad', 'reuse': 'warn', False: 'mute'}
        rsel = dict(D._fields['recheck_state'].selection)
        rbad = {'pass': 'ok', 'pending': 'warn', 'na': 'mute'}
        logs = D.search([], order='id desc', limit=8)
        fails = Check._read_group([('quality_state', '=', 'fail')], ['point_id'], ['__count'])
        fail_rows = [{'label': pt.title or pt.name or '—', 'value': n, 'action': self._act(
            'quality.check', [('quality_state', '=', 'fail'), ('point_id', '=', pt.id)], _('Failed – %s', pt.title))} for pt, n in fails]
        inc = Check.search([('quality_state', '=', 'fail'), ('picking_id.picking_type_code', '=', 'incoming')])
        alerts = [{'text': _('Incoming failure %(t)s · %(v)s', t=ch.title, v=ch.picking_id.partner_id.name or ''), 'tone': 'bad',
                   'action': self._rec(ch)} for ch in inc] or [{'text': _('No incoming failures – every receipt inspected passed'), 'tone': 'ok', 'action': None}]
        for q in self.env['accel.supplier.qualification'].search([('state', '=', 'conditional')]):
            alerts.append({'text': _('%s conditionally approved – %s', q.partner_id.name, q.findings or ''), 'tone': 'warn', 'action': self._rec(q)})
        return {
            'kpis': [
                self._kpi(_('Checks done'), done, _('receipt · work order · handover'), 'n',
                          self._act('quality.check', [('quality_state', '!=', 'none')], _('Quality checks'))),
                self._kpi(_('Failure rate'), '%.1f%%' % rate, _('%s failed checks', failed), 'r' if failed else 'g',
                          self._act('quality.check', [('quality_state', '=', 'fail')], _('Failed checks'))),
                self._kpi(_('Awaiting your decision'), D.search_count([('state', '=', 'draft')]), '',
                          'r' if D.search_count([('state', '=', 'draft')]) else 'g',
                          self._act('accel.qc.disposition', [('state', '=', 'draft')], _('Awaiting decision'))),
                self._kpi(_('Rework share'), '%d%%' % pct(rework, decided), _('of %s decisions', decided), 'n',
                          self._act('accel.qc.disposition', [('decision', '=', 'rework')], _('Rework decisions'))),
                self._kpi(_('Re-checks passed'), '%s / %s' % (rechecked, rework_total), _('closed loop'), 'g',
                          self._act('accel.qc.disposition', [('recheck_state', '=', 'pass')], _('Re-checks passed'))),
            ],
            'rows': [
                [self._tbl(_('Failure disposition log'), _('Who decided what, and why – the audit trail'),
                             [_('Ref'), _('Unit'), _('What failed'), _('Decision'), _('By'), _('Re-check')],
                             [{'cells': [self._cell(d.name), self._cell(d.lot_id.name or d.product_id.name), self._cell(d.failure_note),
                                         self._cell(sel.get(d.decision, 'Awaiting'), bsel[d.decision]), self._cell(d.decided_by.name),
                                         self._cell(rsel[d.recheck_state], rbad[d.recheck_state])], 'action': self._rec(d)} for d in logs], 7,
                             empty=_('No failures recorded')),
                 self._safe(self._b_quality_donut, c, 5)],
                [self._bars(_('Failures by check point'), _('Where problems appear'), fail_rows, 'num', 6, note=_('Click a bar to see the failed checks')),
                 self._alerts(_('Supplier-linked quality'), _('Incoming failures and conditional vendors'), alerts, 6)],
            ],
        }

    # ------------------------------------------------------------------ R&D
    def _d_rnd(self, c):
        S, Eco, FT = self.env['accel.rnd.spend'], self.env['mrp.eco'], self.env['accel.flight.test']
        CA, Cert, Proto = self.env['accel.corrective.action'], self.env['accel.certification'], self.env['accel.prototype']
        sdom = [('date', '>=', c['p'])] if c['p'] else []
        spend = sum(S.search(sdom).mapped('amount'))
        budget = sum(Proto.search([]).mapped('budget'))
        ecos = Eco.search([], order='id desc', limit=6)
        esel = dict(Eco._fields['state'].selection)
        ebad = {'done': 'ok', 'progress': 'info', 'confirmed': 'info', 'rebase': 'warn', 'conflict': 'bad'}
        def eco_status(e):
            wait = e.approval_ids.filtered(lambda a: a.status == 'none' and not a.is_closed)
            return (_('Waiting approval'), 'warn') if e.state == 'progress' and wait else (e.stage_id.name or esel.get(e.state, ''), ebad.get(e.state, 'info'))
        def eco_appr(e):
            tmpl = e.stage_id.approval_template_ids if False else e.approval_ids
            ok = len(e.approval_ids.filtered(lambda a: a.status == 'approved'))
            return '%s / %s' % (ok, len(e.approval_ids))
        fts = FT.search([], order='test_date desc, id desc', limit=6)
        fsel = dict(FT._fields['state'].selection)
        fbad = {'passed': 'ok', 'failed': 'bad', 'in_progress': 'info', 'draft': 'mute'}
        wl = self.env['accel.engineering.workload']
        wl_rows = []
        for emp, h in wl._read_group([('kind', '=', 'logged')], ['employee_id'], ['hours:sum']):
            planned = sum(wl.search([('kind', '=', 'planned'), ('employee_id', '=', emp.id)]).mapped('hours'))
            wl_rows.append({'label': emp.name, 'value': h, 'text': '%.0f / %.0f h' % (h, planned),
                            'action': self._act('accel.engineering.workload', [('employee_id', '=', emp.id)], _('Workload – %s', emp.name))})
        wl_rows.sort(key=lambda r: -r['value'])
        certs_valid = Cert.search_count([('state', '=', 'passed')])
        passed = FT.search_count([('state', '=', 'passed')])
        return {
            'kpis': [
                self._kpi(_('Total R&D spend'), inr(spend), _('of %s budget', inr(budget)) if budget else '', 'n',
                          self._act('accel.rnd.spend', sdom, _('R&D spend'), views=[[False, 'pivot'], [False, 'list']])),
                self._kpi(_('ECOs in progress'), Eco.search_count([('state', '!=', 'done')]), '', 'n',
                          self._act('mrp.eco', [('state', '!=', 'done')], _('ECOs in progress'))),
                self._kpi(_('Flight tests'), '%s / %s' % (passed, FT.search_count([])), _('passed / total'), 'g',
                          self._act('accel.flight.test', [], _('Flight tests'))),
                self._kpi(_('Corrective actions'), CA.search_count([('state', '!=', 'closed')]), _('open'),
                          'r' if CA.search_count([('state', '!=', 'closed')]) else 'g',
                          self._act('accel.corrective.action', [('state', '!=', 'closed')], _('Open corrective actions'))),
                self._kpi(_('Certificates passed'), certs_valid, _('%s still in test', Cert.search_count([('state', '=', 'in_test')])), 'n',
                          self._act('accel.certification', [], _('Certification records'))),
            ],
            'rows': [
                [self._safe(self._b_rnd_bars, c, 6), self._safe(self._b_rnd_type, c, 6)],
                [self._tbl(_('Design changes (ECO)'), _('Old BOM vs new BOM · approvals R&D Head + QC'),
                             [_('ECO'), _('Product'), _('Approvals'), _('Status')],
                             [{'cells': [self._cell(e.name), self._cell(e.product_tmpl_id.name), self._cell(eco_appr(e)),
                                         self._cell(*eco_status(e))], 'action': self._rec(e)} for e in ecos], 6),
                 self._tbl(_('Flight & field tests'), _('Replaces the Excel test sheets'),
                             [_('Report'), _('Unit'), _('Revision'), _('Result')],
                             [{'cells': [self._cell(f.name), self._cell(f.lot_id.name), self._cell(f.revision),
                                         self._cell(fsel[f.state], fbad[f.state])], 'action': self._rec(f)} for f in fts], 6)],
                [self._bars(_('Engineering workload'), _('Hours logged vs planned'), wl_rows, 'num', 12)],
            ],
        }

    # ------------------------------------------------------------------ SERVICE
    def _d_service(self, c):
        Task, T, CA = self.env['project.task'], self.env['helpdesk.ticket'], self.env['accel.corrective.action']
        today = fields.Date.today()
        pend = [('accel_amc_contract_id', '!=', False), ('state', 'not in', ('1_done', '1_canceled'))]
        due60 = pend + [('date_deadline', '<=', fields.Datetime.to_datetime(today + timedelta(days=60)))]
        tasks = Task.search(pend, order='date_deadline', limit=8)
        trig = {'1': 'info', '3': 'info', '6': 'warn', '12': 'mute'}
        open_t = T.search([('stage_id.fold', '=', False)])
        tick_alerts = []
        for t in T.search([], order='id desc', limit=6):
            tone = 'bad' if t.accel_is_recurring else ('ok' if t.stage_id.fold else 'warn')
            txt = '%s · %s %s' % (t.name, t.lot_id.name or '', ('· ' + t.accel_failed_lot_id.name) if t.accel_failed_lot_id else '')
            if t.accel_is_recurring:
                txt += ' · ' + _('%s-time failure of this part – sent to R&D', t.accel_recurrence_count)
            tick_alerts.append({'text': txt, 'tone': tone, 'action': self._rec(t)})
        for ca in CA.search([('state', '!=', 'closed')], limit=3):
            tick_alerts.append({'text': _('%s raised to R&D – %s', ca.reference, ca.name), 'tone': 'warn', 'action': self._rec(ca)})
        by_user = {}
        for t in Task.search(pend):
            for u in t.user_ids:
                by_user[u] = by_user.get(u, 0) + 1
        user_rows = [{'label': u.name, 'value': n, 'text': _('%s visits', n),
                      'action': self._act('project.task', pend + [('user_ids', 'in', u.id)], _('Visits – %s', u.name))}
                     for u, n in sorted(by_user.items(), key=lambda x: -x[1])]
        comp_rows = [{'label': pr.display_name, 'value': n, 'action': self._act(
            'helpdesk.ticket', [('accel_failed_component_id', '=', pr.id)], _('Failures – %s', pr.name))}
            for pr, n in T._read_group([('accel_failed_component_id', '!=', False)], ['accel_failed_component_id'], ['__count'])]
        drones = self.env['stock.lot'].search([('product_id.product_tmpl_id.accel_category', '=', 'drone')])
        warranty = len([l for l in drones if l.accel_warranty_end and l.accel_warranty_end >= today])
        return {
            'kpis': [
                self._kpi(_('AMC visits pending'), Task.search_count(pend), '', 'n', self._act('project.task', pend, _('AMC visits'))),
                self._kpi(_('Due in 60 days'), Task.search_count(due60), '', 'r' if Task.search_count(due60) else 'g',
                          self._act('project.task', due60, _('AMC visits due in 60 days'))),
                self._kpi(_('Open tickets'), len(open_t), '', 'r' if open_t else 'g', self._act('helpdesk.ticket', [('stage_id.fold', '=', False)], _('Open tickets'))),
                self._kpi(_('Recurring failures'), T.search_count([('accel_ca_id', '!=', False)]), _('sent to R&D'), 'r',
                          self._act('accel.corrective.action', [], _('Corrective actions'))),
                self._kpi(_('Units under warranty'), warranty, _('12 months from delivery'), 'n',
                          self._act('stock.lot', [('id', 'in', drones.filtered(lambda l: l.accel_warranty_end and l.accel_warranty_end >= today).ids)], _('Units under warranty'))),
            ],
            'rows': [
                [self._tbl(_('AMC due list'), _("Generated from each unit's own trigger (1 month / 6 months / yearly)"),
                             [_('Visit'), _('Unit'), _('Due'), _('Engineer')],
                             [{'cells': [self._cell(t.name), self._cell(t.accel_lot_id.name), self._cell(self._dt(t.date_deadline)),
                                         self._cell(', '.join(t.user_ids.mapped('name')))], 'action': self._rec(t)} for t in tasks], 7),
                 self._alerts(_('Warranty tickets'), _('Tied to the unit serial and the failed part'), tick_alerts or [{'text': _('No tickets'), 'tone': 'ok', 'action': None}], 5)],
                [self._bars(_('Field engineer workload'), _('Pending visits'), user_rows, 'num', 6),
                 self._bars(_('Failures by component'), _('Feeds engineering'), comp_rows, 'num', 6)],
            ],
        }

    # ------------------------------------------------------------------ FINANCE
    def _d_finance(self, c):
        Move, AML = self.env['account.move'], self.env['account.move.line']
        rec_dom, pay_dom, od_dom, rec, pay, overdue, cash = self._fin_numbers()
        out_tax = AML.search([('parent_state', '=', 'posted'), ('tax_line_id.type_tax_use', '=', 'sale'), ('tax_line_id.amount', '>', 0)])
        in_tax = AML.search([('parent_state', '=', 'posted'), ('tax_line_id.type_tax_use', '=', 'purchase'), ('tax_line_id.amount', '>', 0)])
        tds = AML.search([('parent_state', '=', 'posted'), ('tax_line_id.amount', '<', 0)])
        gst_net = -sum(out_tax.mapped('balance')) - sum(in_tax.mapped('balance'))
        docs = Move.search([('move_type', 'in', ('out_invoice', 'in_invoice')), ('state', '=', 'posted')], order='invoice_date desc, id desc', limit=8)
        psel = {'not_paid': ('Open', 'bad'), 'partial': ('Part paid', 'warn'), 'in_payment': ('Paid', 'ok'), 'paid': ('Paid', 'ok')}
        def taxname(m):
            t = m.invoice_line_ids.tax_ids
            return ', '.join(t.mapped('name'))[:34] or ('Import' if m.currency_id != m.company_id.currency_id else '—')
        today = fields.Date.today()
        buckets = [(_('Not yet due'), rec_dom + [('invoice_date_due', '>=', today)]),
                   (_('1–30 days overdue'), rec_dom + [('invoice_date_due', '<', today), ('invoice_date_due', '>=', today - timedelta(days=30))]),
                   (_('31–60 days overdue'), rec_dom + [('invoice_date_due', '<', today - timedelta(days=30)), ('invoice_date_due', '>=', today - timedelta(days=60))]),
                   (_('60+ days overdue'), rec_dom + [('invoice_date_due', '<', today - timedelta(days=60))])]
        age_rows = [{'label': lbl, 'value': sum(Move.search(d).mapped('amount_residual_signed')), 'action': self._act('account.move', d, lbl)} for lbl, d in buckets]
        stl = self.env['account.bank.statement.line'].search([('is_reconciled', '=', False)], order='date desc', limit=6)
        st_dom = [('is_reconciled', '=', False)]
        posted_inv = Move.search_count([('move_type', '=', 'out_invoice'), ('state', '=', 'posted')])
        alerts = [{'text': _('GSTR-1 ready · %s sales invoices posted', posted_inv), 'tone': 'ok',
                   'action': self._act('account.move', [('move_type', '=', 'out_invoice'), ('state', '=', 'posted')], _('Sales invoices'))},
                  {'text': _('GSTR-3B ready · output %(o)s, input credit %(i)s', o=inr(-sum(out_tax.mapped('balance'))), i=inr(sum(in_tax.mapped('balance')))),
                   'tone': 'ok', 'action': self._act('account.move.line', [('id', 'in', (out_tax + in_tax).ids)], _('GST lines'))},
                  {'text': _('TDS deducted %s – to be deposited', inr(-sum(tds.mapped('balance')))), 'tone': 'warn',
                   'action': self._act('account.move.line', [('id', 'in', tds.ids)], _('TDS lines'))},
                  {'text': _('E-invoice / e-way bill need the GST portal connection (configured per company)'), 'tone': 'warn', 'action': None}]
        return {
            'kpis': [
                self._kpi(_('Receivables'), inr(rec), _('%s overdue', inr(overdue)), 'r' if overdue else 'g', self._act('account.move', rec_dom, _('Open customer invoices'))),
                self._kpi(_('Payables'), inr(pay), '', 'n', self._act('account.move', pay_dom, _('Open vendor bills'))),
                self._kpi(_('Cash & bank'), inr(cash), _('%s statement lines to reconcile', self.env['account.bank.statement.line'].search_count(st_dom)), 'n',
                          self._act('account.move.line', [('parent_state', '=', 'posted'), ('account_id.account_type', '=', 'asset_cash')], _('Cash & bank'))),
                self._kpi(_('GST payable (net)'), inr(gst_net), _('output − input credit'), 'n', self._act('account.move.line', [('id', 'in', (out_tax + in_tax).ids)], _('GST lines'))),
                self._kpi(_('TDS deducted'), inr(-sum(tds.mapped('balance'))), '', 'n', self._act('account.move.line', [('id', 'in', tds.ids)], _('TDS lines'))),
            ],
            'rows': [
                [self._tbl(_('Invoices & bills'), _('GST type applied automatically (CGST+SGST within state, IGST across states)'),
                             [_('Document'), _('Party'), _('Tax'), _('Amount'), _('Status')],
                             [{'cells': [self._cell(m.name), self._cell(m.partner_id.name), self._cell(taxname(m)), self._cell(inr(m.amount_total)),
                                         self._cell(*psel.get(m.payment_state, ('—', 'mute')))], 'action': self._rec(m)} for m in docs], 7),
                 self._alerts(_('Compliance'), _('Replaces Tally and Spectrum'), alerts, 5)],
                [self._bars(_('Receivable ageing'), _('Open invoices by due date'), age_rows, 'inr', 6),
                 self._tbl(_('Bank reconciliation'), _('Statement lines waiting to match'), [_('Date'), _('Reference'), _('Amount')],
                             [{'cells': [self._cell(self._dt(s.date)), self._cell(s.payment_ref), self._cell(inr(s.amount), 'ok' if s.amount > 0 else 'warn')],
                               'action': self._rec(s)} for s in stl], 6, empty=_('Everything is reconciled'))],
            ],
        }

    # ------------------------------------------------------------------ HR
    def _d_hr(self, c):
        # Time Off / Payroll / Recruitment are optional apps: when one is not installed its tiles show zero instead of failing.
        env = self.env
        Emp, Att = env['hr.employee'], env['hr.attendance']
        Leave = env['hr.leave'] if 'hr.leave' in env else None
        App = env['hr.applicant'] if 'hr.applicant' in env else None
        Run = env['hr.payslip.run'] if 'hr.payslip.run' in env else None
        Mx = env['accel.training.matrix']
        today_start = fields.Datetime.to_datetime(fields.Date.today())
        present_dom = [('check_in', '>=', today_start), ('check_out', '=', False)]
        adom = [('check_in', '>=', fields.Datetime.to_datetime(c['p']))] if c['p'] else []
        dep_rows = [{'label': d.name or '—', 'value': h, 'text': '%.0f h' % h, 'action': self._act(
            'hr.attendance', adom + [('employee_id.department_id', '=', d.id)], _('Attendance – %s', d.name))}
            for d, h in Att._read_group(adom, ['department_id'], ['worked_hours:sum']) if d]
        dep_rows.sort(key=lambda r: -r['value'])
        leave_dom = [('state', '=', 'confirm')]
        run = Run.search([], order='date_end desc', limit=1) if Run is not None else None
        net = sum(run.slip_ids.mapped('net_wage')) if run else 0
        jobs = env['hr.job'].search([('no_of_recruitment', '>', 0)])
        stage_rows = [{'label': s.name, 'value': n, 'action': self._act('hr.applicant', [('stage_id', '=', s.id)], _('Applicants – %s', s.name))}
                      for s, n in (App._read_group([], ['stage_id'], ['__count']) if App is not None else [])]
        gaps = Mx.search([('status', '=', 'gap')], order='gap desc', limit=8)
        gap_all = Mx.search_count([('status', '=', 'gap')])
        pending_leaves = Leave.search(leave_dom, limit=4) if Leave is not None else []
        leaves_n = Leave.search_count(leave_dom) if Leave is not None else 0
        alerts = [{'text': _('%(e)s – leave %(a)s to %(b)s awaiting approval', e=l.employee_id.name, a=self._dt(l.date_from), b=self._dt(l.date_to)),
                   'tone': 'warn', 'action': self._rec(l)} for l in pending_leaves]
        if gap_all:
            alerts.append({'text': _('%(g)s training gaps across %(n)s technicians', g=gap_all, n=len(Mx.search([('status', '=', 'gap')]).mapped('employee_id'))),
                           'tone': 'bad', 'action': self._act('accel.training.matrix', [('status', '=', 'gap')], _('Training gaps'))})
        if run:
            alerts.append({'text': _('Payroll %(n)s confirmed for %(c)s employees', n=run.name, c=len(run.slip_ids)), 'tone': 'ok', 'action': self._rec(run)})
        return {
            'kpis': [
                self._kpi(_('Headcount'), Emp.search_count([]), _('%s departments', self.env['hr.department'].search_count([])), 'n',
                          self._act('hr.employee', [], _('Employees'))),
                self._kpi(_('Present now'), Att.search_count(present_dom), _('biometric check-ins today'), 'n', self._act('hr.attendance', present_dom, _('Present now'))),
                self._kpi(_('Leaves to approve'), leaves_n, '', 'r' if leaves_n else 'g',
                          self._act('hr.leave', leave_dom, _('Leaves to approve')) if Leave is not None else None),
                self._kpi(_('Last payroll (net)'), inr(net), run.name if run else '', 'g', self._act('hr.payslip.run', [], _('Payslip batches')) if run else None),
                self._kpi(_('Open positions'), sum(jobs.mapped('no_of_recruitment')), _('%s applicants', App.search_count([]) if App is not None else 0), 'n',
                          self._act('hr.applicant', [], _('Applicants')) if App is not None else None),
            ],
            'rows': [
                [self._bars(_('Labour hours per department'), _('From biometric attendance'), dep_rows, 'num', 6),
                 self._bars(_('Recruitment pipeline'), _('Applicants by stage'), stage_rows, 'num', 6)],
                [self._tbl(_('Technician training matrix'), _('Current level vs required · gaps link to the course'),
                             [_('Technician'), _('Skill'), _('Level'), _('Required'), _('Course')],
                             [{'cells': [self._cell(g.employee_id.name), self._cell(g.skill_id.name), self._cell('%d%%' % g.level_progress, 'bad'),
                                         self._cell('%d%%' % g.required_progress), self._cell(g.course_id.name)],
                               'action': self._rec(g.employee_id)} for g in gaps], 7, empty=_('No training gaps')),
                 self._alerts(_('Needs attention'), _('HR actions'), alerts, 5)],
            ],
        }

    # ------------------------------------------------------------------ TRACEABILITY
    @api.model
    def trace_suggest(self, term):
        self._accel_check_access()
        lots = self.env['stock.lot'].sudo().search([('name', 'ilike', term or '')], limit=8, order='name')
        return [{'id': l.id, 'name': l.name, 'product': l.product_id.display_name} for l in lots]

    def _t_receipt(self, lot):
        ml = self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('state', '=', 'done'),
                                                 ('picking_id.picking_type_code', '=', 'incoming')], order='date asc', limit=1)
        pick = ml.picking_id
        po = pick.purchase_id if pick else self.env['purchase.order']
        return pick, po, ml.date

    def _t_qc(self, lot):
        checks = self.env['quality.check'].search([('lot_id', '=', lot.id), ('quality_state', '!=', 'none')])
        if not checks:
            picks = self.env['stock.move.line'].search([('lot_id', '=', lot.id)]).picking_id
            checks = self.env['quality.check'].search([('picking_id', 'in', picks.ids), ('quality_state', '!=', 'none'),
                                                       ('product_id', '=', lot.product_id.id)])
        if not checks:
            return ('n/a', 'mute')
        return ('Fail', 'bad') if any(ch.quality_state == 'fail' for ch in checks) else ('Pass', 'ok')

    def _t_mo_of(self, lot):
        ml = self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('state', '=', 'done'), ('move_id.production_id', '!=', False)], limit=1)
        return ml.move_id.production_id

    def _t_components(self, lot, level, rows):
        mo = self._t_mo_of(lot)
        for ml in mo.move_raw_ids.move_line_ids.filtered(lambda m: m.lot_id and m.lot_id != lot):
            pick, po, rdate = self._t_receipt(ml.lot_id)
            qc = self._t_qc(ml.lot_id)
            rows.append({'level': level, 'product': ml.product_id.display_name, 'lot_id': ml.lot_id.id, 'lot': ml.lot_id.name,
                         'vendor': (po.partner_id or pick.partner_id).name or ('Built in ' + (self._t_mo_of(ml.lot_id).name or 'house') if self._t_mo_of(ml.lot_id) else 'Opening stock'),
                         'vendor_action': self._rec(po.partner_id) if po else None,
                         'po': po.name or '', 'po_action': self._rec(po) if po else None,
                         'received': self._dt(rdate), 'qc': qc[0], 'qc_tone': qc[1], 'mo': mo.name})
            if level < 3 and self._t_mo_of(ml.lot_id):
                self._t_components(ml.lot_id, level + 1, rows)

    @api.model
    def _trace_check_domain(self, lot, product, mls):
        """Quality checks of a serial: on the serial itself, on its receipt, or on the MO that built it (shop-floor checks)."""
        built = mls.move_id.production_id
        return ['|', '|', ('lot_id', '=', lot.id),
                '&', ('picking_id', 'in', mls.picking_id.ids), ('product_id', '=', product.id),
                '&', ('production_id', 'in', built.ids), ('product_id', '=', product.id)]

    @api.model
    def trace(self, lot_id=None, name=None):
        self._accel_check_access()
        # cross-department read-only view (the group above gates it; opening a linked record still checks rights)
        self = self.sudo()
        Lot = self.env['stock.lot']
        lot = Lot.browse(lot_id).exists() if lot_id else Lot.search([('name', '=ilike', (name or '').strip())], limit=1)
        if not lot:
            return {'error': _('No serial number found for "%s".', name or '')}
        product = lot.product_id
        mls = self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('state', '=', 'done')], order='date desc, id desc')
        # status
        last = mls[:1]
        quant = self.env['stock.quant'].search([('lot_id', '=', lot.id), ('quantity', '>', 0), ('location_id.usage', '=', 'internal')], limit=1)
        customer = self.env['res.partner']
        out = mls.filtered(lambda m: m.picking_id.picking_type_code == 'outgoing')[:1]
        status, tone = _('Unknown'), 'mute'
        if quant:
            status, tone = _('In stock · %s', quant.location_id.complete_name), 'info'
        if out and (not quant or out.date >= (mls.filtered(lambda m: m.location_dest_id.usage == 'internal')[:1].date or out.date)):
            customer = out.picking_id.partner_id
            status, tone = _('Delivered to %s', customer.name), 'ok'
        consumed = mls.filtered(lambda m: m.move_id.raw_material_production_id)[:1]
        scrapped = mls.filtered(lambda m: m.location_dest_id.scrap_location)[:1]
        if scrapped:
            status, tone = _('Scrapped'), 'bad'
        elif consumed and not quant and not out:
            unit = consumed.move_id.raw_material_production_id.lot_producing_id
            status, tone = _('Built into %s', unit.name or consumed.move_id.raw_material_production_id.name), 'info'
        mo = self._t_mo_of(lot)
        sale = out.picking_id.sale_id if out and 'sale_id' in out.picking_id._fields else self.env['sale.order']
        invoices = sale.invoice_ids.filtered(lambda i: i.state == 'posted')
        tender = sale.accel_tender_id if sale else self.env['accel.tender']
        pick_in, po, rdate = self._t_receipt(lot)

        # components inside this unit, or units this component went into
        comps, used = [], []
        self._t_components(lot, 0, comps)
        for ml in self.env['stock.move.line'].search([('lot_id', '=', lot.id), ('state', '=', 'done'), ('move_id.raw_material_production_id', '!=', False)]):
            m = ml.move_id.raw_material_production_id
            for u in m.move_finished_ids.move_line_ids.filtered('lot_id'):
                d = self.env['stock.move.line'].search([('lot_id', '=', u.lot_id.id), ('state', '=', 'done'),
                                                         ('picking_id.picking_type_code', '=', 'outgoing')], order='date desc', limit=1)
                used.append({'lot_id': u.lot_id.id, 'lot': u.lot_id.name, 'product': u.product_id.display_name, 'mo': m.name,
                             'mo_action': self._rec(m), 'customer': d.picking_id.partner_id.name or '',
                             'delivered': self._dt(d.date)})

        # timeline
        ev = []
        for ml in mls:
            pt = ml.picking_id.picking_type_code
            mv = ml.move_id
            if pt == 'incoming':
                ev.append((ml.date, _('Received in %s', ml.location_dest_id.warehouse_id.code or ml.location_dest_id.name),
                           _('Vendor %(v)s · %(p)s', v=ml.picking_id.partner_id.name or '', p=ml.picking_id.purchase_id.name or ''), 'ok', self._rec(ml.picking_id)))
            elif pt == 'outgoing':
                ev.append((ml.date, _('Delivered to customer'), _('%(c)s · %(p)s', c=ml.picking_id.partner_id.name or '', p=ml.picking_id.name), 'ok', self._rec(ml.picking_id)))
            elif pt == 'internal':
                ev.append((ml.date, _('Moved %(a)s → %(b)s', a=ml.location_id.warehouse_id.code or ml.location_id.name, b=ml.location_dest_id.warehouse_id.code or ml.location_dest_id.name), ml.picking_id.name, '', self._rec(ml.picking_id)))
            elif mv.production_id:
                ev.append((ml.date, _('Built · %s', mv.production_id.name), _('BOM %s', mv.production_id.bom_id.code or 'rework'), 'ok', self._rec(mv.production_id)))
            elif mv.raw_material_production_id:
                m = mv.raw_material_production_id
                ev.append((ml.date, _('Consumed in %s', m.name), _('into %s', m.lot_producing_id.name or m.product_id.name), '', self._rec(m)))
            elif ml.location_dest_id.scrap_location:
                ev.append((ml.date, _('Scrapped'), '', 'bad', None))
        for ch in self.env['quality.check'].search(self._trace_check_domain(lot, product, mls) + [('quality_state', '!=', 'none')]):
            ev.append((ch.write_date, _('QC: %s', ch.title or ch.name), ch.quality_state.upper(), 'bad' if ch.quality_state == 'fail' else 'ok', self._rec(ch)))
        for d in self.env['accel.qc.disposition'].search([('lot_id', '=', lot.id)]):
            ev.append((d.decision_date or d.create_date, _('QC decision: %s', (d.decision or 'pending').upper()), d.decision_reason or d.failure_note or '', 'bad', self._rec(d)))
        for f in self.env['accel.flight.test'].search([('lot_id', '=', lot.id)]):
            ev.append((fields.Datetime.to_datetime(f.test_date), _('Flight test %s', f.name), '%s · %s' % (f.revision, f.result_summary), 'ok' if f.state == 'passed' else 'bad', self._rec(f)))
        tickets = self.env['helpdesk.ticket'].search(['|', ('lot_id', '=', lot.id), ('accel_failed_lot_id', '=', lot.id)])
        for t in tickets:
            ev.append((t.create_date, _('Ticket: %s', t.name), _('Failed part %s', t.accel_failed_component_id.name or ''), 'bad', self._rec(t)))
        tasks = self.env['project.task'].search([('accel_lot_id', '=', lot.id)])
        for t in tasks:
            ev.append((t.date_deadline or t.create_date, t.name, ', '.join(t.user_ids.mapped('name')), 'ok' if t.state == '1_done' else '', self._rec(t)))
        for inv in invoices:
            ev.append((fields.Datetime.to_datetime(inv.invoice_date), _('Invoice %s', inv.name), _('%(a)s · %(s)s', a=inr(inv.amount_total), s=inv.payment_state.replace('_', ' ')), 'ok', self._rec(inv)))
        ev = [e for e in ev if e[0]]
        ev.sort(key=lambda e: e[0], reverse=True)
        timeline = [{'date': self._dt(e[0]), 'title': e[1], 'sub': e[2], 'tone': e[3], 'action': e[4]} for e in ev]

        amc = self.env['accel.amc.line'].search([('lot_id', '=', lot.id)])
        nxt = tasks.filtered(lambda t: t.state not in ('1_done', '1_canceled') and t.date_deadline).sorted('date_deadline')[:1]
        flights = self.env['accel.flight.test'].search([('lot_id', '=', lot.id)])
        checks = self.env['quality.check'].search(self._trace_check_domain(lot, product, mls))
        disp = self.env['accel.qc.disposition'].search([('lot_id', '=', lot.id)])
        cas = tickets.accel_ca_id
        return {
            'lot': {'id': lot.id, 'name': lot.name, 'product': product.display_name, 'status': status, 'tone': tone,
                    'category': product.product_tmpl_id.accel_category,
                    'serial_policy': dict(product.product_tmpl_id._fields['accel_serial_policy'].selection).get(product.product_tmpl_id.accel_serial_policy),
                    'bom': mo.bom_id.code or '', 'mo': mo.name or '', 'mo_action': self._rec(mo) if mo else None,
                    'customer': customer.name or '', 'customer_action': self._rec(customer) if customer else None,
                    'delivered': self._dt(out.date) if out else '', 'warranty': self._dt(lot.accel_warranty_end),
                    'warranty_ok': bool(lot.accel_warranty_end and lot.accel_warranty_end >= fields.Date.today()),
                    'lot_action': self._rec(lot), 'open_tickets': len(tickets.filtered(lambda t: not t.stage_id.fold)),
                    'receipt': ('%s · %s' % (po.partner_id.name, self._dt(rdate))) if po else ''},
            'components': comps, 'used_in': used, 'timeline': timeline,
            'cards': {
                'sales': [self._pair(_('Sales order'), sale), self._pair(_('Tender'), tender), self._pair(_('Invoice'), invoices[:1]),
                          {'k': _('Payment'), 'v': (invoices[:1].payment_state or '—').replace('_', ' ').title(), 'action': None}],
                'quality': [{'k': _('Quality checks'), 'v': '%s pass / %s fail' % (len(checks.filtered(lambda c: c.quality_state == 'pass')), len(checks.filtered(lambda c: c.quality_state == 'fail'))),
                             'action': self._act('quality.check', [('id', 'in', checks.ids)], _('Checks – %s', lot.name))},
                            {'k': _('QC decisions'), 'v': ', '.join(d.decision or 'pending' for d in disp) or '—', 'action': self._act('accel.qc.disposition', [('id', 'in', disp.ids)], _('QC decisions')) if disp else None},
                            {'k': _('Flight tests'), 'v': ', '.join('%s %s' % (f.name, f.state) for f in flights[:2]) or '—', 'action': self._act('accel.flight.test', [('id', 'in', flights.ids)], _('Flight tests')) if flights else None},
                            self._pair(_('Receipt / vendor'), po)],
                'service': [{'k': _('AMC'), 'v': ', '.join(amc.mapped('contract_id.name')) or '—', 'action': self._act('accel.amc.line', [('id', 'in', amc.ids)], _('AMC lines')) if amc else None},
                            {'k': _('Next visit'), 'v': self._dt(nxt.date_deadline) or '—', 'action': self._rec(nxt) if nxt else None},
                            {'k': _('Tickets'), 'v': _('%(o)s open · %(t)s total', o=len(tickets.filtered(lambda t: not t.stage_id.fold)), t=len(tickets)),
                             'action': self._act('helpdesk.ticket', [('id', 'in', tickets.ids)], _('Tickets')) if tickets else None},
                            {'k': _('Corrective action'), 'v': ', '.join(cas.mapped('reference')) or '—', 'action': self._rec(cas[:1]) if cas else None}],
            },
        }

    def _pair(self, key, rec):
        return {'k': key, 'v': (rec[:1].display_name or rec[:1].name) if rec else '—', 'action': self._rec(rec[:1]) if rec else None}
