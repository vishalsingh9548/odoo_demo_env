# -*- coding: utf-8 -*-
"""The eight Voltrak role dashboards. Each `_dashboard_<role>` returns the
numbers for one screen; the shared screen in static/src renders whatever comes back.
Everything is read with the logged-in user's own rights, so a click on a tile or
bar opens exactly the records that were counted."""
from collections import defaultdict
from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models


class VtDashboard(models.AbstractModel):
    _inherit = 'vt.dashboard'

    # ------------------------------------------------------------------ helpers
    @api.model
    def _sum_by_month(self, model, date_field, amount_field, domain=None, count=6):
        labels, values, domains = [], [], []
        for label, start, end in self._months(count):
            dom = list(domain or []) + self._range(date_field, start, end)
            row = self.env[model]._read_group(dom, [], ['%s:sum' % amount_field])
            labels.append(label)
            values.append(round(row[0][0] or 0.0, 2))
            domains.append(dom)
        return labels, values, domains

    @api.model
    def _company_amount(self, rec, field='amount_total'):
        company = rec.company_id or self.env.company
        return rec.currency_id._convert(rec[field], company.currency_id, company, rec.date_order or self._today()) \
            if rec.currency_id else rec[field]

    @api.model
    def _tone(self, value, warn_at, bad_at, higher_is_bad=True):
        if higher_is_bad:
            return 'bad' if value >= bad_at else ('warn' if value >= warn_at else 'good')
        return 'bad' if value <= bad_at else ('warn' if value <= warn_at else 'good')

    @api.model
    def _shortage_products(self):
        """Buyable, stock-tracked parts and how they stand: (product, on hand, incoming, outgoing, forecast)."""
        products = self.env['product.product'].search([('seller_ids', '!=', False), ('is_storable', '=', True)])
        return [(p, p.qty_available, p.incoming_qty, p.outgoing_qty, p.virtual_available) for p in products]

    @api.model
    def _qc_counts(self, domain=None):
        Check = self.env['quality.check']
        base = list(domain or [])
        return (Check.search_count(base + [('quality_state', '=', 'pass')]),
                Check.search_count(base + [('quality_state', '=', 'fail')]))

    # ------------------------------------------------------------------ 1. Sales & CRM
    @api.model
    def _dashboard_sales(self):
        Lead, Order = self.env['crm.lead'], self.env['sale.order']
        today = self._today()
        open_dom = [('active', '=', True), ('probability', '<', 100), ('type', '=', 'opportunity')]
        open_leads = Lead.search(open_dom)
        pipeline = sum(open_leads.mapped('expected_revenue'))
        won_dom, lost_dom = [('won_status', '=', 'won')], [('active', '=', False), ('probability', '=', 0)]
        won, lost = Lead.search_count(won_dom), Lead.search_count(lost_dom)
        quotes_dom = [('state', 'in', ('draft', 'sent'))]
        quotes = Order.search(quotes_dom)
        booked_dom = [('state', '=', 'sale')]
        month_start = today.replace(day=1)
        booked_month = Order.search(booked_dom + [('date_order', '>=', fields.Date.to_string(month_start))])
        margins = Order.search(booked_dom).filtered('margin_percent')
        avg_margin = sum(margins.mapped('margin_percent')) / len(margins) * 100 if margins else 0
        overdue_dom = [('activity_state', '=', 'overdue'), ('active', '=', True)]
        overdue = Lead.search_count(overdue_dom)

        kpis = [
            self._kpi('Open opportunities', len(open_leads), sub='in the pipeline now', icon='fa-bullseye',
                      model='crm.lead', domain=open_dom),
            self._kpi('Pipeline value', pipeline, 'money', sub='expected revenue, open deals', icon='fa-line-chart',
                      model='crm.lead', domain=open_dom),
            self._kpi('Quotes waiting', len(quotes), sub=self._money_text(sum(quotes.mapped('amount_total'))) + ' on the table',
                      icon='fa-file-text-o', tone='warn' if len(quotes) > 8 else '', model='sale.order', domain=quotes_dom),
            self._kpi('Booked this month', sum(booked_month.mapped('amount_total')), 'money',
                      sub='%s confirmed orders' % len(booked_month), icon='fa-handshake-o', tone='good', model='sale.order',
                      domain=booked_dom + [('date_order', '>=', fields.Date.to_string(month_start))]),
            self._kpi('Win rate', self._pct(won, won + lost), 'pct', sub='%s won, %s lost' % (won, lost),
                      icon='fa-trophy', tone=self._tone(self._pct(won, won + lost), 35, 20, False), model='crm.lead', domain=won_dom),
            self._kpi('Average margin', avg_margin, 'pct', sub='on confirmed orders', icon='fa-percent',
                      tone=self._tone(avg_margin, 22, 12, False), model='sale.order', domain=booked_dom),
            self._kpi('Overdue follow-ups', overdue, sub='activities past due', icon='fa-bell-o',
                      tone='bad' if overdue else 'good', model='crm.lead', domain=overdue_dom),
        ]

        stage_l, stage_c, stage_d = self._group_selection('crm.lead', 'stage_id', open_dom)
        src_l, src_c, src_d = self._group_selection('crm.lead', 'source_id', open_dom, empty_label='Direct / unknown')
        lost_l, lost_c, lost_d = self._group_selection('crm.lead', 'lost_reason_id', lost_dom, empty_label='No reason given', order='desc')
        month_l, month_v, month_d = self._sum_by_month('sale.order', 'date_order', 'amount_total', booked_dom)
        qm_l, qm_c, qm_d = self._count_by_month('sale.order', 'date_order', [('state', 'in', ('sale', 'sent', 'draft'))])
        cust = defaultdict(float)
        for so in Order.search(booked_dom):
            cust[so.partner_id] += so.amount_total
        top = sorted(cust, key=lambda p: -cust[p])[:6]

        cards = [
            self._card('stage', 'Pipeline by stage', 'Open opportunities per CRM stage', 'hbar', stage_l,
                       [{'label': 'Opportunities', 'color': 'accent', 'data': stage_c, 'domains': stage_d}],
                       model='crm.lead', span=3, source='crm.lead · stage_id'),
            self._card('source', 'Where leads come from', 'Website, channel partner, tender...', 'doughnut', src_l,
                       [{'label': 'Leads', 'data': src_c, 'domains': src_d}], model='crm.lead', span=3, source='crm.lead · source_id'),
            self._card('booked', 'Orders booked per month', 'Confirmed order value', 'bar', month_l,
                       [{'label': 'Order value', 'color': 'accent', 'data': month_v, 'domains': month_d}],
                       model='sale.order', span=2, source='sale.order · amount_total'),
            self._card('lost', 'Why we lose deals', 'Lost reasons', 'hbar', lost_l[:6],
                       [{'label': 'Lost', 'color': 'fail', 'data': lost_c[:6], 'domains': lost_d[:6]}],
                       model='crm.lead', span=2, source='crm.lead · lost_reason_id'),
            self._card('cust', 'Top customers', 'Confirmed order value', 'hbar', [p.name for p in top],
                       [{'label': 'Order value', 'color': 'info', 'data': [round(cust[p]) for p in top],
                         'domains': [booked_dom + [('partner_id', '=', p.id)] for p in top]}],
                       model='sale.order', span=2, source='sale.order · partner_id'),
        ]
        rows = []
        for so in quotes.sorted('date_order')[:8]:
            m = (so.margin_percent or 0) * 100
            rows.append({'id': so.id, 'cells': [
                so.name, so.partner_id.name or '', self._money_text(so.amount_total),
                {'text': '%.0f%%' % m, 'pill': 'good' if m >= 22 else ('warn' if m >= 12 else 'bad')},
                {'text': 'Sent' if so.state == 'sent' else 'Draft', 'pill': 'neutral'},
                '%s' % (self._days_since(so.date_order) or 0)]})
        table = self._tbl('Open quotations', 'sale.order',
                          [('Quote', 'start'), ('Customer', 'start'), ('Value', 'end'), ('Margin', 'end'), ('Status', 'start'), ('Days open', 'end')],
                          rows, source='sale.order · draft / sent', empty='No open quotations.')
        self._axis_titles(cards, {'stage': ('Opportunities', 'Stage'), 'booked': ('Month', 'Order value'),
                                  'lost': ('Deals lost', 'Reason'), 'cust': ('Order value', 'Customer')})
        return {'title': 'Sales & CRM', 'accent': '#5b8def', 'intro': 'Enquiries to signed orders: pipeline, quote margin and why deals are lost.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 2. Procurement & Vendors
    @api.model
    def _dashboard_procurement(self):
        PO, Info = self.env['purchase.order'], self.env['product.supplierinfo']
        rfq_dom = [('state', 'in', ('draft', 'sent'))]
        approve_dom = [('state', '=', 'to approve')]
        confirmed_dom = [('state', 'in', ('purchase', 'done'))]
        month_start = fields.Date.to_string(self._today().replace(day=1))
        pos = PO.search(confirmed_dom)
        month_pos = pos.filtered(lambda p: p.date_order and p.date_order.date() >= self._today().replace(day=1))
        spend_month = sum(self._company_amount(p) for p in month_pos)
        infos = Info.search([])
        multi = defaultdict(set)
        for i in infos:
            multi[i.product_tmpl_id].add(i.partner_id)
        covered = len([t for t, v in multi.items() if len(v) >= 2])
        avg_lead = sum(infos.mapped('delay')) / len(infos) if infos else 0
        foreign = pos.filtered(lambda p: p.currency_id != p.company_id.currency_id)
        late_dom = [('state', '=', 'purchase'), ('date_planned', '<', fields.Datetime.to_string(fields.Datetime.now())),
                    ('receipt_status', '!=', 'full')]

        kpis = [
            self._kpi('Open RFQs', PO.search_count(rfq_dom), sub='waiting for vendor price', icon='fa-envelope-open-o',
                      model='purchase.order', domain=rfq_dom),
            self._kpi('Awaiting approval', PO.search_count(approve_dom), sub='over the approval limit', icon='fa-gavel',
                      tone='warn' if PO.search_count(approve_dom) else 'good', model='purchase.order', domain=approve_dom),
            self._kpi('Spend this month', spend_month, 'money', sub='%s purchase orders' % len(month_pos), icon='fa-shopping-cart',
                      model='purchase.order', domain=confirmed_dom + [('date_order', '>=', month_start)]),
            self._kpi('Imported orders', self._pct(len(foreign), len(pos)), 'pct', sub='%s in USD / CNY' % len(foreign),
                      icon='fa-globe', model='purchase.order', domain=[('id', 'in', foreign.ids)]),
            self._kpi('Parts with 2+ vendors', self._pct(covered, len(multi)), 'pct', sub='%s of %s parts can be compared' % (covered, len(multi)),
                      icon='fa-balance-scale', tone=self._tone(self._pct(covered, len(multi)), 80, 50, False),
                      model='product.supplierinfo', domain=[]),
            self._kpi('Average lead time', avg_lead, 'dec', 'd', sub='across all vendor prices', icon='fa-clock-o',
                      model='product.supplierinfo', domain=[]),
            self._kpi('Late deliveries', PO.search_count(late_dom), sub='past the promised date', icon='fa-truck',
                      tone='bad' if PO.search_count(late_dom) else 'good', model='purchase.order', domain=late_dom),
        ]
        spend = defaultdict(float)
        for p in pos:
            spend[p.partner_id] += self._company_amount(p)
        top = sorted(spend, key=lambda v: -spend[v])[:7]
        cur_l, cur_c, cur_d = self._group_selection('purchase.order', 'currency_id', confirmed_dom)
        mo_l, mo_v, mo_d = self._count_by_month('purchase.order', 'date_order', confirmed_dom)
        # price comparison: parts with several vendors, landed cost per vendor
        comp = [(t, Info.search([('product_tmpl_id', '=', t.id)])) for t, v in multi.items() if len(v) >= 2]
        comp = sorted(comp, key=lambda x: -(max(x[1].mapped('vt_landed_company')) - min(x[1].mapped('vt_landed_company'))) /
                      (max(x[1].mapped('vt_landed_company')) or 1))[:6]
        vendors = []
        for _t, infos_ in comp:
            for i in infos_:
                if i.partner_id not in vendors:
                    vendors.append(i.partner_id)
        vendors = vendors[:3]
        datasets = []
        for v in vendors:
            data, doms = [], []
            for t, infos_ in comp:
                m = infos_.filtered(lambda i, v=v: i.partner_id == v)[:1]
                data.append(round(m.vt_landed_company, 2) if m else 0)
                doms.append([('product_tmpl_id', '=', t.id), ('partner_id', '=', v.id)])
            datasets.append({'label': v.name, 'data': data, 'domains': doms, 'color': None})
        lead_by_vendor = defaultdict(list)
        for i in infos:
            lead_by_vendor[i.partner_id].append(i.delay)
        lv = sorted(lead_by_vendor, key=lambda v: -sum(lead_by_vendor[v]) / len(lead_by_vendor[v]))[:7]
        cards = [
            self._card('spend', 'Spend by vendor', 'Confirmed purchase orders, company currency', 'hbar', [v.name for v in top],
                       [{'label': 'Spend', 'color': 'accent', 'data': [round(spend[v]) for v in top],
                         'domains': [confirmed_dom + [('partner_id', '=', v.id)] for v in top]}],
                       model='purchase.order', span=3, source='purchase.order · partner_id'),
            self._card('compare', 'Vendor price comparison', 'Landed cost per unit of the biggest price gaps', 'bar',
                       [t.name for t, _ in comp], datasets, model='product.supplierinfo', span=3,
                       source='product.supplierinfo · vt_landed_company'),
            self._card('lead', 'Vendor lead time', 'Average days to deliver', 'hbar', [v.name for v in lv],
                       [{'label': 'Days', 'color': 'warn', 'data': [round(sum(lead_by_vendor[v]) / len(lead_by_vendor[v]), 1) for v in lv],
                         'domains': [[('partner_id', '=', v.id)] for v in lv]}],
                       model='product.supplierinfo', span=2, source='product.supplierinfo · delay'),
            self._card('cur', 'Orders by currency', 'USD, CNY and INR purchase orders', 'doughnut', cur_l,
                       [{'label': 'Orders', 'data': cur_c, 'domains': cur_d}], model='purchase.order', span=2,
                       source='purchase.order · currency_id'),
            self._card('mo', 'Purchase orders per month', 'By order date', 'line', mo_l,
                       [{'label': 'Orders', 'data': mo_v, 'domains': mo_d}], model='purchase.order', span=2,
                       source='purchase.order · date_order'),
        ]
        rows = []
        for t, infos_ in comp:
            low = min(infos_, key=lambda i: i.vt_landed_company)
            high = max(infos_, key=lambda i: i.vt_landed_company)
            save = self._pct(high.vt_landed_company - low.vt_landed_company, high.vt_landed_company)
            rows.append({'id': low.id, 'cells': [t.name, low.partner_id.name, self._money_text(low.vt_landed_company),
                                                 self._money_text(high.vt_landed_company),
                                                 {'text': '%.0f%%' % save, 'pill': 'good' if save >= 10 else 'neutral'}]})
        table = self._tbl('Best rate by part', 'product.supplierinfo',
                          [('Part', 'start'), ('Best vendor', 'start'), ('Best landed', 'end'), ('Highest landed', 'end'), ('Saving', 'end')],
                          rows, source='product.supplierinfo · landed cost', empty='No part has more than one vendor price yet.')
        self._axis_titles(cards, {'spend': ('Spend', 'Vendor'), 'compare': ('Part', 'Landed cost per unit'),
                                  'lead': ('Days', 'Vendor'), 'mo': ('Month', 'Orders')})
        return {'title': 'Procurement & Vendors', 'accent': '#e0952b', 'intro': 'RFQs, best-rate vendor comparison, landed cost and delivery performance.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 3. Stores & Shortage
    @api.model
    def _dashboard_stores(self):
        Quant, Picking, Lot = self.env['stock.quant'], self.env['stock.picking'], self.env['stock.lot']
        rows_ = self._shortage_products()
        short = [r for r in rows_ if r[4] < 0]
        covered = [r for r in rows_ if r[1] < r[3] and r[4] >= 0]
        quants = Quant.search([('location_id.usage', '=', 'internal')])
        value = sum(q.quantity * q.product_id.standard_price for q in quants)
        recv_dom = [('picking_type_code', '=', 'incoming'), ('state', 'in', ('assigned', 'confirmed', 'waiting'))]
        out_dom = [('picking_type_code', '=', 'outgoing'), ('state', '=', 'assigned')]
        quar_dom = [('vt_quarantine', '=', True)]
        short_ids = [r[0].id for r in short]

        kpis = [
            self._kpi('Stock value', value, 'money', sub='all internal locations', icon='fa-cubes', model='stock.quant',
                      domain=[('location_id.usage', '=', 'internal')]),
            self._kpi('Components short', len(short), sub='forecast below zero', icon='fa-exclamation-triangle',
                      tone='bad' if short else 'good', model='product.product', domain=[('id', 'in', short_ids)]),
            self._kpi('Covered by incoming', len(covered), sub='on hand is low but a PO is coming', icon='fa-ship',
                      tone='warn' if covered else 'good', model='product.product', domain=[('id', 'in', [r[0].id for r in covered])]),
            self._kpi('Receipts to process', Picking.search_count(recv_dom), sub='chips, cells, PCBs on the way', icon='fa-download',
                      model='stock.picking', domain=recv_dom),
            self._kpi('Ready to dispatch', Picking.search_count(out_dom), sub='delivery orders ready', icon='fa-truck',
                      model='stock.picking', domain=out_dom),
            self._kpi('Quarantined lots', Lot.search_count(quar_dom), sub='blocked after a failed QC', icon='fa-ban',
                      tone='bad' if Lot.search_count(quar_dom) else 'good', model='stock.lot', domain=quar_dom),
        ]
        worst = sorted(rows_, key=lambda r: r[4])[:8]
        by_loc = defaultdict(float)
        loc_obj = {}
        for q in quants:
            by_loc[q.location_id.id] += q.quantity * q.product_id.standard_price
            loc_obj[q.location_id.id] = q.location_id
        locs = sorted(by_loc, key=lambda l: -by_loc[l])[:7]
        st_l, st_c, st_d = self._group_selection('stock.picking', 'state', [('picking_type_code', '=', 'incoming')])
        pt_l, pt_c, pt_d = self._group_selection('stock.picking', 'picking_type_id', [('state', 'not in', ('done', 'cancel'))])
        cards = [
            self._card('avail', 'On hand vs incoming vs demand', 'The 8 tightest components', 'bar', [r[0].name for r in worst], [
                {'label': 'On hand', 'color': 'pass', 'data': [round(r[1], 1) for r in worst], 'domains': [[('id', '=', r[0].id)] for r in worst]},
                {'label': 'Incoming', 'color': 'info', 'data': [round(r[2], 1) for r in worst], 'domains': [[('id', '=', r[0].id)] for r in worst]},
                {'label': 'Demand', 'color': 'warn', 'data': [round(r[3], 1) for r in worst], 'domains': [[('id', '=', r[0].id)] for r in worst]},
            ], model='product.product', span=4, source='product.product · qty_available, incoming_qty, outgoing_qty'),
            self._card('loc', 'Stock value by location', 'Where the money is sitting', 'hbar', [loc_obj[l].display_name for l in locs],
                       [{'label': 'Value', 'color': 'accent', 'data': [round(by_loc[l]) for l in locs],
                         'domains': [[('location_id', '=', l)] for l in locs]}], model='stock.quant', span=2,
                       source='stock.quant · location_id'),
            self._card('recv', 'Receipts by status', 'Vendor deliveries', 'doughnut', st_l, [{'label': 'Receipts', 'data': st_c, 'domains': st_d}],
                       model='stock.picking', span=3, source='stock.picking · state'),
            self._card('ops', 'Open transfers by type', 'Receipts, subcontracting, delivery', 'hbar', pt_l,
                       [{'label': 'Transfers', 'color': 'info', 'data': pt_c, 'domains': pt_d}], model='stock.picking', span=3,
                       source='stock.picking · picking_type_id'),
        ]
        rows = []
        for p, onhand, inc, out, fc in sorted(short, key=lambda r: r[4])[:8]:
            seller = p.seller_ids.sorted(lambda s: s.vt_landed_company or s.price)[:1]
            rows.append({'id': p.id, 'cells': [p.display_name, '%g' % onhand, '%g' % inc, '%g' % out,
                                               {'text': '%g' % fc, 'pill': 'bad'}, seller.partner_id.name or '-',
                                               '%s d' % (seller.delay if seller else '-')]})
        table = self._tbl('Components that need an RFQ', 'product.product',
                          [('Component', 'start'), ('On hand', 'end'), ('Incoming', 'end'), ('Demand', 'end'), ('Forecast', 'end'),
                           ('Best vendor', 'start'), ('Lead time', 'end')],
                          rows, source='product.product · virtual_available < 0', empty='No component is short.')
        self._axis_titles(cards, {'avail': ('Component', 'Quantity'), 'loc': ('Stock value', 'Location'), 'ops': ('Transfers', 'Type')})
        return {'title': 'Stores & Shortage', 'accent': '#16a085', 'intro': 'Do we have enough chips and cells to promise a date? On hand versus demand versus incoming.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 4. Production
    @api.model
    def _dashboard_production(self):
        MO, WO, Check = self.env['mrp.production'], self.env['mrp.workorder'], self.env['quality.check']
        today = self._today()
        prog_dom = [('state', '=', 'progress')]
        wait_dom = [('state', 'in', ('confirmed', 'draft'))]
        done_dom = [('state', '=', 'done')]
        month = fields.Date.to_string(today.replace(day=1))
        built = MO.search(done_dom + [('date_finished', '>=', month)])
        wo_open = [('state', 'in', ('ready', 'progress', 'pending', 'waiting'))]
        late_dom = [('state', 'in', ('confirmed', 'progress')), ('date_start', '<', fields.Datetime.to_string(fields.Datetime.now()))]
        eol_dom = [('production_id', '!=', False)]
        p, f = self._qc_counts(eol_dom)
        sub_dom = [('picking_type_code', '=', 'incoming'), ('move_ids.is_subcontract', '=', True),
                   ('state', 'not in', ('done', 'cancel'))]
        sub_late_dom = sub_dom + [('date_deadline', '<', fields.Datetime.to_string(fields.Datetime.now()))]
        kpis = [
            self._kpi('Building now', MO.search_count(prog_dom), sub='manufacturing orders in progress', icon='fa-cogs', model='mrp.production', domain=prog_dom),
            self._kpi('Waiting to start', MO.search_count(wait_dom), sub='confirmed, not started', icon='fa-hourglass-half', model='mrp.production', domain=wait_dom),
            self._kpi('Units built this month', sum(built.mapped('product_qty')), 'int', 'units', sub='%s orders closed' % len(built), icon='fa-check-square-o',
                      tone='good', model='mrp.production', domain=done_dom + [('date_finished', '>=', month)]),
            self._kpi('Running late', MO.search_count(late_dom), sub='started past scheduled date', icon='fa-clock-o',
                      tone='bad' if MO.search_count(late_dom) else 'good', model='mrp.production', domain=late_dom),
            self._kpi('Work orders open', WO.search_count(wo_open), sub='on the shop floor', icon='fa-wrench', model='mrp.workorder', domain=wo_open),
            self._kpi('Test pass rate', self._pct(p, p + f), 'pct', sub='insulation, burn-in, EOL', icon='fa-flask',
                      tone=self._tone(self._pct(p, p + f), 95, 85, False), model='quality.check', domain=eol_dom + [('quality_state', '=', 'pass')]),
            self._kpi('PCBA at assembler', self.env['stock.picking'].search_count(sub_dom), sub='subcontract receipts pending', icon='fa-microchip',
                      model='stock.picking', domain=sub_dom),
            self._kpi('PCBA overdue', self.env['stock.picking'].search_count(sub_late_dom), sub='past the subcontractor due date', icon='fa-exclamation-circle',
                      tone='bad' if self.env['stock.picking'].search_count(sub_late_dom) else 'good', model='stock.picking', domain=sub_late_dom),
        ]
        sub_open = self.env['stock.picking'].search(sub_dom, limit=8, order='date_deadline')
        st_l, st_c, st_d = self._group_selection('mrp.production', 'state', [])
        mo_l, mo_v, mo_d = self._sum_by_month('mrp.production', 'date_finished', 'product_qty', done_dom)
        wc_l, wc_c, wc_d = self._group_selection('mrp.workorder', 'workcenter_id', wo_open, order='desc')
        tests = defaultdict(lambda: [0, 0])
        for c in Check.search(eol_dom + [('quality_state', 'in', ('pass', 'fail'))]):
            tests[c.title or c.name][0 if c.quality_state == 'pass' else 1] += 1
        names = list(tests)[:7]
        cards = [
            self._card('state', 'Manufacturing orders by status', 'All orders', 'doughnut', st_l, [{'label': 'Orders', 'data': st_c, 'domains': st_d}],
                       model='mrp.production', span=2, source='mrp.production · state'),
            self._card('built', 'Units built per month', 'Cabinets and modules completed', 'bar', mo_l,
                       [{'label': 'Units', 'color': 'accent', 'data': mo_v, 'domains': mo_d}], model='mrp.production', span=2,
                       source='mrp.production · product_qty'),
            self._card('wc', 'Open work orders by work center', 'Where the queue is', 'hbar', wc_l,
                       [{'label': 'Work orders', 'color': 'warn', 'data': wc_c, 'domains': wc_d}], model='mrp.workorder', span=2,
                       source='mrp.workorder · workcenter_id'),
            self._card('subc', 'PCBA at the subcontractor: progress', 'Share of process steps finished, per open receipt', 'hbar',
                       [p.name + ' · ' + (p.partner_id.name or '') for p in sub_open],
                       [{'label': 'Progress %', 'color': 'accent', 'data': [p.vt_subcon_progress for p in sub_open],
                         'domains': [[('id', '=', p.id)] for p in sub_open]}],
                       model='stock.picking', span=6, source='stock.picking · subcontract receipts') if sub_open else None,
            self._card('tests', 'Assembly tests: pass vs fail', 'Insulation, burn-in and EOL sign-off', 'bar', names, [
                {'label': 'Pass', 'color': 'pass', 'data': [tests[n][0] for n in names],
                 'domains': [eol_dom + [('title', '=', n), ('quality_state', '=', 'pass')] for n in names]},
                {'label': 'Fail', 'color': 'fail', 'data': [tests[n][1] for n in names],
                 'domains': [eol_dom + [('title', '=', n), ('quality_state', '=', 'fail')] for n in names]}],
                model='quality.check', span=6, source='quality.check · production_id'),
        ]
        rows = []
        for mo in MO.search([('state', 'in', ('confirmed', 'progress'))], order='date_start')[:8]:
            done_wo = len(mo.workorder_ids.filtered(lambda w: w.state == 'done'))
            tot = len(mo.workorder_ids)
            rows.append({'id': mo.id, 'cells': [mo.name, mo.product_id.display_name, '%g' % mo.product_qty,
                                                {'text': dict(mo._fields['state'].selection)[mo.state], 'pill': 'good' if mo.state == 'progress' else 'warn'},
                                                self._short_date(mo.date_start), '%s / %s' % (done_wo, tot)]})
        table = self._tbl('Orders on the floor', 'mrp.production',
                          [('Order', 'start'), ('Product', 'start'), ('Qty', 'end'), ('Status', 'start'), ('Scheduled', 'start'), ('Steps done', 'end')],
                          rows, source='mrp.production · confirmed / progress', empty='Nothing is being built.')
        self._axis_titles(cards, {'built': ('Month', 'Units'), 'wc': ('Work orders', 'Work center'), 'tests': ('Test', 'Checks')})
        return {'title': 'Production', 'accent': '#7b61ff', 'intro': 'Module-to-rack assembly, EOL tests and PCBA at the subcontractor.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 5. Quality
    @api.model
    def _dashboard_quality(self):
        VQ, Lot, Act = self.env['vt.vendor.quality'], self.env['stock.lot'], self.env['vt.corrective.action']
        now = fields.Datetime.now()
        p, f = self._qc_counts([('picking_id', '!=', False)])
        month_ago = fields.Datetime.to_string(now - timedelta(days=30))
        fail30 = [('quality_state', '=', 'fail'), ('control_date', '>=', month_ago)]
        quar_dom = [('vt_quarantine', '=', True)]
        open_act = [('state', '!=', 'closed')]
        vendors = defaultdict(lambda: [0, 0])
        for r in VQ.search([]):
            vendors[r.vendor_id][0] += r.passed
            vendors[r.vendor_id][1] += r.failed
        rates = {v: self._pct(x[1], x[0] + x[1]) for v, x in vendors.items() if v}
        worst = max(rates, key=rates.get) if rates else False
        alert_dom = [('stage_id.done', '=', False)]
        kpis = [
            self._kpi('Incoming QC pass rate', self._pct(p, p + f), 'pct', sub='%s checks done' % (p + f), icon='fa-check-circle',
                      tone=self._tone(self._pct(p, p + f), 95, 85, False), model='quality.check', domain=[('picking_id', '!=', False), ('quality_state', '=', 'pass')]),
            self._kpi('Failures, last 30 days', self.env['quality.check'].search_count(fail30), sub='all quality checks', icon='fa-times-circle',
                      tone='bad' if self.env['quality.check'].search_count(fail30) else 'good', model='quality.check', domain=fail30),
            self._kpi('Quarantined lots', Lot.search_count(quar_dom), sub='cannot be used until released', icon='fa-ban',
                      tone='bad' if Lot.search_count(quar_dom) else 'good', model='stock.lot', domain=quar_dom),
            self._kpi('Corrective actions open', Act.search_count(open_act), sub='same part failed repeatedly', icon='fa-flag',
                      tone='warn' if Act.search_count(open_act) else 'good', model='vt.corrective.action', domain=open_act),
            self._kpi('Worst vendor', rates[worst] if worst else 0, 'pct', sub=worst.name if worst else 'no data', icon='fa-thumbs-down',
                      tone=self._tone(rates[worst], 5, 10) if worst else '', model='vt.vendor.quality', domain=[('vendor_id', '=', worst.id)] if worst else []),
            self._kpi('Quality alerts open', self.env['quality.alert'].search_count(alert_dom), sub='raised from failures', icon='fa-bell',
                      model='quality.alert', domain=alert_dom),
        ]
        vs = sorted(rates, key=lambda v: -rates[v])[:7]
        pm = [self._range('control_date', s, e) + [('quality_state', '=', 'pass')] for _l, s, e in self._months()]
        fm = [self._range('control_date', s, e) + [('quality_state', '=', 'fail')] for _l, s, e in self._months()]
        Check = self.env['quality.check']
        parts = defaultdict(int)
        for c in Check.search([('quality_state', '=', 'fail')]):
            parts[c.product_id] += 1
        tp = sorted(parts, key=lambda x: -parts[x])[:7]
        act_l, act_c, act_d = self._group_selection('vt.corrective.action', 'state', [])
        cards = [
            self._card('vendor', 'Reject rate by vendor', '% of incoming checks that failed', 'hbar', [v.name for v in vs],
                       [{'label': 'Reject %', 'color': 'fail', 'data': [rates[v] for v in vs],
                         'domains': [[('vendor_id', '=', v.id)] for v in vs]}], model='vt.vendor.quality', span=3,
                       source='vt.vendor.quality · failed / total'),
            self._card('trend', 'Pass vs fail per month', 'All quality checks', 'bar', [l for l, _s, _e in self._months()], [
                {'label': 'Pass', 'color': 'pass', 'data': [Check.search_count(d) for d in pm], 'domains': pm},
                {'label': 'Fail', 'color': 'fail', 'data': [Check.search_count(d) for d in fm], 'domains': fm}],
                model='quality.check', span=3, source='quality.check · quality_state'),
            self._card('parts', 'Parts that fail most', 'Number of failed checks', 'hbar', [x.name for x in tp],
                       [{'label': 'Failures', 'color': 'warn', 'data': [parts[x] for x in tp],
                         'domains': [[('product_id', '=', x.id), ('quality_state', '=', 'fail')] for x in tp]}],
                       model='quality.check', span=3, source='quality.check · product_id'),
            self._card('act', 'Corrective actions', 'Where each repeat failure stands', 'doughnut', act_l,
                       [{'label': 'Actions', 'data': act_c, 'domains': act_d}], model='vt.corrective.action', span=3,
                       source='vt.corrective.action · state'),
        ]
        rows = []
        for a in Act.search(open_act, order='fail_count desc')[:8]:
            rows.append({'id': a.id, 'cells': [a.name, a.product_id.display_name, a.vendor_id.name or '-',
                                               {'text': str(a.fail_count), 'pill': 'bad' if a.fail_count >= 3 else 'warn'},
                                               dict(a._fields['source'].selection)[a.source],
                                               {'text': 'ECO raised' if a.eco_id else 'No ECO yet', 'pill': 'good' if a.eco_id else 'neutral'}]})
        table = self._tbl('Repeat failures to fix', 'vt.corrective.action',
                          [('Reference', 'start'), ('Part', 'start'), ('Vendor', 'start'), ('Failures', 'end'), ('Found in', 'start'), ('Engineering', 'start')],
                          rows, source='vt.corrective.action · open', empty='No repeat failure is open.')
        self._axis_titles(cards, {'vendor': ('Reject %', 'Vendor'), 'trend': ('Month', 'Checks'), 'parts': ('Failures', 'Part')})
        return {'title': 'Quality', 'accent': '#d6455d', 'intro': 'Incoming chip/cell/PCB checks, rejects per vendor, quarantine and repeat failures.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 6. After-sales & AMC
    @api.model
    def _dashboard_aftersales(self):
        T, Lot, Order = self.env['helpdesk.ticket'], self.env['stock.lot'], self.env['sale.order']
        today = self._today()
        open_dom = [('close_date', '=', False)]
        warr_dom = open_dom + [('vt_warranty_state', '=', 'active')]
        sla_dom = open_dom + [('sla_deadline', '<', fields.Datetime.to_string(fields.Datetime.now()))]
        repeat = T.search(open_dom).filtered('vt_repeat_failure')
        sub_ok = 'is_subscription' in Order._fields
        sub_dom = [('is_subscription', '=', True), ('subscription_state', '=', '3_progress')] if sub_ok else [('id', '=', 0)]
        subs = Order.search(sub_dom)
        mrr = sum(subs.mapped('recurring_monthly')) if sub_ok else 0
        soon = fields.Date.to_string(today + timedelta(days=60))
        exp_dom = [('vt_warranty_end', '>=', fields.Date.to_string(today)), ('vt_warranty_end', '<=', soon)]
        kpis = [
            self._kpi('Open tickets', T.search_count(open_dom), sub='customer complaints', icon='fa-ticket', model='helpdesk.ticket', domain=open_dom),
            self._kpi('Under warranty', T.search_count(warr_dom), sub='open tickets covered by warranty', icon='fa-shield', model='helpdesk.ticket', domain=warr_dom),
            self._kpi('SLA breached', T.search_count(sla_dom), sub='past the deadline', icon='fa-clock-o',
                      tone='bad' if T.search_count(sla_dom) else 'good', model='helpdesk.ticket', domain=sla_dom),
            self._kpi('Repeat failures', len(repeat), sub='same part failed twice', icon='fa-repeat',
                      tone='warn' if repeat else 'good', model='helpdesk.ticket', domain=[('id', 'in', repeat.ids)]),
            self._kpi('Active AMC / software', len(subs), sub='subscriptions running', icon='fa-refresh', tone='good', model='sale.order', domain=sub_dom),
            self._kpi('Monthly recurring revenue', mrr, 'money', sub='EMS software + AMC', icon='fa-inr', model='sale.order', domain=sub_dom),
            self._kpi('Warranty ending in 60 days', Lot.search_count(exp_dom), sub='good upsell moment for AMC', icon='fa-calendar-times-o',
                      tone='warn' if Lot.search_count(exp_dom) else '', model='stock.lot', domain=exp_dom),
        ]
        stage_l, stage_c, stage_d = self._group_selection('helpdesk.ticket', 'stage_id', [])
        part_l, part_c, part_d = self._group_selection('helpdesk.ticket', 'vt_failed_part_id', [('vt_failed_part_id', '!=', False)], order='desc')
        war_l, war_c, war_d = [], [], []
        for key, label in (('active', 'In warranty'), ('expired', 'Out of warranty')):
            dom = [('vt_warranty_state', '=', key)]
            war_l.append(label)
            war_c.append(Lot.search_count(dom))
            war_d.append(dom)
        exp_l, exp_c, exp_d = [], [], []
        first = today.replace(day=1)
        for k in range(6):
            s, e = first + relativedelta(months=k), first + relativedelta(months=k + 1)
            dom = self._range('vt_warranty_end', s, e)
            exp_l.append(s.strftime('%b'))
            exp_c.append(Lot.search_count(dom))
            exp_d.append(dom)
        tk_l, tk_c, tk_d = self._count_by_month('helpdesk.ticket', 'create_date')
        cards = [
            self._card('stage', 'Tickets by stage', 'Complaint to resolution', 'hbar', stage_l, [{'label': 'Tickets', 'color': 'accent', 'data': stage_c, 'domains': stage_d}],
                       model='helpdesk.ticket', span=2, source='helpdesk.ticket · stage_id'),
            self._card('part', 'Parts that fail in the field', 'Failed component on tickets', 'hbar', part_l[:7],
                       [{'label': 'Tickets', 'color': 'fail', 'data': part_c[:7], 'domains': part_d[:7]}], model='helpdesk.ticket', span=2,
                       source='helpdesk.ticket · vt_failed_part_id'),
            self._card('war', 'Warranty position of delivered units', 'By serial number', 'doughnut', war_l, [{'label': 'Units', 'data': war_c, 'domains': war_d}],
                       model='stock.lot', span=2, source='stock.lot · vt_warranty_state'),
            self._card('exp', 'Warranties ending, next 6 months', 'Units to approach for AMC', 'bar', exp_l,
                       [{'label': 'Units', 'color': 'warn', 'data': exp_c, 'domains': exp_d}], model='stock.lot', span=3, source='stock.lot · vt_warranty_end'),
            self._card('tk', 'Tickets raised per month', 'Volume trend', 'line', tk_l, [{'label': 'Tickets', 'data': tk_c, 'domains': tk_d}],
                       model='helpdesk.ticket', span=3, source='helpdesk.ticket · create_date'),
        ]
        rows = []
        for t in T.search(open_dom, order='create_date')[:8]:
            w = t.vt_warranty_state
            rows.append({'id': t.id, 'cells': [
                t.ticket_ref or str(t.id), t.partner_id.name or '', t.lot_id.name or '-', t.vt_failed_part_id.name or '-',
                {'text': {'active': 'In warranty', 'expired': 'Expired', 'na': 'n/a', False: 'n/a'}[w], 'pill': 'good' if w == 'active' else ('bad' if w == 'expired' else 'neutral')},
                {'text': 'Repeat' if t.vt_repeat_failure else '-', 'pill': 'warn' if t.vt_repeat_failure else 'neutral'},
                '%s' % (self._days_since(t.create_date) or 0)]})
        table = self._tbl('Open tickets', 'helpdesk.ticket',
                          [('Ticket', 'start'), ('Customer', 'start'), ('Serial', 'start'), ('Failed part', 'start'), ('Warranty', 'start'), ('Repeat', 'start'), ('Days open', 'end')],
                          rows, source='helpdesk.ticket · open', empty='No open ticket.')
        self._axis_titles(cards, {'stage': ('Tickets', 'Stage'), 'part': ('Tickets', 'Part'), 'exp': ('Month', 'Units'), 'tk': ('Month', 'Tickets')})
        return {'title': 'After-sales & AMC', 'accent': '#0e9aa7', 'intro': 'Complaints, warranty by serial number, repeat failures and recurring AMC / EMS software revenue.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 7. Finance
    @api.model
    def _dashboard_finance(self):
        Move = self.env['account.move']
        today = self._today()
        ar = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]
        ap = [('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]
        od = ar + [('invoice_date_due', '<', fields.Date.to_string(today))]
        month = fields.Date.to_string(today.replace(day=1))
        inv_m = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('invoice_date', '>=', month)]
        sum_ = lambda dom, f='amount_residual_signed': abs(Move._read_group(dom, [], ['%s:sum' % f])[0][0] or 0)
        recv, overdue = sum_(ar), sum_(od)
        kpis = [
            self._kpi('Receivable', recv, 'money', sub='%s open invoices' % Move.search_count(ar), icon='fa-arrow-circle-down', model='account.move', domain=ar),
            self._kpi('Overdue', overdue, 'money', sub='%s%% of receivable' % round(self._pct(overdue, recv)), icon='fa-exclamation-circle',
                      tone=self._tone(self._pct(overdue, recv), 15, 30), model='account.move', domain=od),
            self._kpi('Payable', sum_(ap), 'money', sub='%s vendor bills to pay' % Move.search_count(ap), icon='fa-arrow-circle-up', model='account.move', domain=ap),
            self._kpi('Invoiced this month', sum_(inv_m, 'amount_total_signed'), 'money', sub='GST invoices raised', icon='fa-file-text', tone='good', model='account.move', domain=inv_m),
            self._kpi('Foreign-currency bills', Move.search_count(ap + [('currency_id', '!=', self.env.company.currency_id.id)]), sub='USD / CNY vendor bills',
                      icon='fa-globe', model='account.move', domain=ap + [('currency_id', '!=', self.env.company.currency_id.id)]),
        ]
        bands = [('Not due', None, 0), ('1 - 30 days', 1, 30), ('31 - 60 days', 31, 60), ('61 - 90 days', 61, 90), ('90+ days', 91, None)]
        a_l, a_v, a_d = [], [], []
        for label, lo, hi in bands:
            if lo is None:
                dom = ar + [('invoice_date_due', '>=', fields.Date.to_string(today))]
            else:
                dom = ar + [('invoice_date_due', '<=', fields.Date.to_string(today - timedelta(days=lo)))]
                if hi:
                    dom.append(('invoice_date_due', '>=', fields.Date.to_string(today - timedelta(days=hi))))
            a_l.append(label)
            a_v.append(round(sum_(dom)))
            a_d.append(dom)
        by_c = defaultdict(float)
        for m in Move.search(ar):
            by_c[m.partner_id] += abs(m.amount_residual_signed)
        topc = sorted(by_c, key=lambda p: -by_c[p])[:7]
        cur_l, cur_c, cur_d = self._group_selection('account.move', 'currency_id', [('move_type', '=', 'in_invoice'), ('state', '=', 'posted')])
        mo_l, mo_v, mo_d = self._sum_by_month('account.move', 'invoice_date', 'amount_total_signed', [('move_type', '=', 'out_invoice'), ('state', '=', 'posted')])
        pay_l, pay_c, pay_d = self._group_selection('account.move', 'payment_state', [('move_type', '=', 'out_invoice'), ('state', '=', 'posted')])
        cards = [
            self._card('age', 'Receivable ageing', 'Unpaid customer invoices by days overdue', 'bar', a_l,
                       [{'label': 'Amount due', 'color': ['pass', 'warn', 'warn', 'fail', 'fail'], 'data': a_v, 'domains': a_d}],
                       model='account.move', span=3, source='account.move · invoice_date_due'),
            self._card('cust', 'Who owes us', 'Top customers by amount due', 'hbar', [p.name for p in topc],
                       [{'label': 'Due', 'color': 'accent', 'data': [round(by_c[p]) for p in topc], 'domains': [ar + [('partner_id', '=', p.id)] for p in topc]}],
                       model='account.move', span=3, source='account.move · partner_id'),
            self._card('inv', 'Invoiced per month', 'GST invoice value', 'bar', mo_l, [{'label': 'Invoiced', 'color': 'info', 'data': mo_v, 'domains': mo_d}],
                       model='account.move', span=2, source='account.move · amount_total_signed'),
            self._card('cur', 'Vendor bills by currency', 'USD, CNY, INR', 'doughnut', cur_l, [{'label': 'Bills', 'data': cur_c, 'domains': cur_d}],
                       model='account.move', span=2, source='account.move · currency_id'),
            self._card('pay', 'Invoice payment status', 'Customer invoices', 'doughnut', pay_l, [{'label': 'Invoices', 'data': pay_c, 'domains': pay_d}],
                       model='account.move', span=2, source='account.move · payment_state'),
        ]
        rows = []
        for m in Move.search(od, order='invoice_date_due')[:8]:
            days = (today - m.invoice_date_due).days
            rows.append({'id': m.id, 'cells': [m.name, m.partner_id.name or '', self._short_date(m.invoice_date_due),
                                               {'text': '%s d' % days, 'pill': 'bad' if days > 60 else 'warn'},
                                               self._money_text(abs(m.amount_residual_signed)),
                                               dict(m._fields['payment_state'].selection).get(m.payment_state, '')]})
        table = self._tbl('Overdue invoices', 'account.move',
                          [('Invoice', 'start'), ('Customer', 'start'), ('Due', 'start'), ('Overdue', 'end'), ('Amount due', 'end'), ('Status', 'start')],
                          rows, source='account.move · overdue', empty='No overdue invoices.')
        self._axis_titles(cards, {'age': ('Days overdue', 'Amount due'), 'cust': ('Amount due', 'Customer'), 'inv': ('Month', 'Invoiced')})
        return {'title': 'Finance', 'accent': '#2f9e6b', 'intro': 'GST invoices, receivable ageing and multi-currency vendor bills.',
                'kpis': kpis, 'cards': cards, 'table': table}

    # ------------------------------------------------------------------ 8. Management
    @api.model
    def _dashboard_management(self):
        Order, Lead, Move, T = self.env['sale.order'], self.env['crm.lead'], self.env['account.move'], self.env['helpdesk.ticket']
        today = self._today()
        month = fields.Date.to_string(today.replace(day=1))
        open_dom = [('active', '=', True), ('probability', '<', 100), ('type', '=', 'opportunity')]
        booked = [('state', '=', 'sale'), ('date_order', '>=', month)]
        ar = [('move_type', '=', 'out_invoice'), ('state', '=', 'posted'), ('payment_state', 'in', ('not_paid', 'partial'))]
        recv = abs(Move._read_group(ar, [], ['amount_residual_signed:sum'])[0][0] or 0)
        p, f = self._qc_counts([('picking_id', '!=', False)])
        short = [r for r in self._shortage_products() if r[4] < 0]
        built = self.env['mrp.production'].search([('state', '=', 'done'), ('date_finished', '>=', month)])
        open_t = [('close_date', '=', False)]
        kpis = [
            self._kpi('Pipeline', sum(Lead.search(open_dom).mapped('expected_revenue')), 'money', sub='open opportunities', icon='fa-bullseye', model='crm.lead', domain=open_dom),
            self._kpi('Booked this month', sum(Order.search(booked).mapped('amount_total')), 'money', sub='confirmed orders', icon='fa-handshake-o', tone='good', model='sale.order', domain=booked),
            self._kpi('Units built', sum(built.mapped('product_qty')), 'int', 'units', sub='this month', icon='fa-cogs', model='mrp.production', domain=[('state', '=', 'done'), ('date_finished', '>=', month)]),
            self._kpi('Components short', len(short), sub='stop the line if not fixed', icon='fa-exclamation-triangle', tone='bad' if short else 'good',
                      model='product.product', domain=[('id', 'in', [r[0].id for r in short])]),
            self._kpi('Incoming QC pass rate', self._pct(p, p + f), 'pct', sub='chips, cells, PCBs', icon='fa-check-circle',
                      tone=self._tone(self._pct(p, p + f), 95, 85, False), model='quality.check', domain=[('picking_id', '!=', False)]),
            self._kpi('Receivable', recv, 'money', sub='money to collect', icon='fa-inr', model='account.move', domain=ar),
            self._kpi('Open tickets', T.search_count(open_t), sub='field complaints', icon='fa-ticket', tone='warn' if T.search_count(open_t) > 5 else '', model='helpdesk.ticket', domain=open_t),
        ]
        o_l, o_v, o_d = self._sum_by_month('sale.order', 'date_order', 'amount_total', [('state', '=', 'sale')])
        stage_l, stage_c, stage_d = self._group_selection('crm.lead', 'stage_id', open_dom)
        st_l, st_c, st_d = self._group_selection('sale.order', 'state', [])
        Check = self.env['quality.check']
        rej = []
        for _l, s, e in self._months():
            dom = self._range('control_date', s, e) + [('picking_id', '!=', False)]
            ok, bad = self._qc_counts(dom)
            rej.append((self._pct(bad, ok + bad), dom + [('quality_state', '=', 'fail')]))
        tk_l, tk_c, tk_d = self._count_by_month('helpdesk.ticket', 'create_date')
        mo_l, mo_v, mo_d = self._sum_by_month('mrp.production', 'date_finished', 'product_qty', [('state', '=', 'done')])
        cards = [
            self._card('orders', 'Order value per month', 'Confirmed sales', 'bar', o_l, [{'label': 'Orders', 'color': 'accent', 'data': o_v, 'domains': o_d}],
                       model='sale.order', span=2, source='sale.order · amount_total'),
            self._card('funnel', 'Sales pipeline', 'Open opportunities by stage', 'hbar', stage_l, [{'label': 'Deals', 'color': 'info', 'data': stage_c, 'domains': stage_d}],
                       model='crm.lead', span=2, source='crm.lead · stage_id'),
            self._card('ostate', 'Orders by status', 'Quotes, orders, cancelled', 'doughnut', st_l, [{'label': 'Orders', 'data': st_c, 'domains': st_d}],
                       model='sale.order', span=2, source='sale.order · state'),
            self._card('built', 'Units built', 'Production output per month', 'bar', mo_l, [{'label': 'Units', 'color': 'pass', 'data': mo_v, 'domains': mo_d}],
                       model='mrp.production', span=2, source='mrp.production · product_qty'),
            self._card('rej', 'Incoming reject rate', '% failed, per month', 'line', [l for l, _s, _e in self._months()],
                       [{'label': 'Reject %', 'data': [r[0] for r in rej], 'domains': [r[1] for r in rej]}], model='quality.check', span=2,
                       source='quality.check · failed / total'),
            self._card('tk', 'Customer tickets', 'Raised per month', 'line', tk_l, [{'label': 'Tickets', 'data': tk_c, 'domains': tk_d}],
                       model='helpdesk.ticket', span=2, source='helpdesk.ticket · create_date'),
        ]
        rows = []
        for so in Order.search([('state', '=', 'sale'), ('delivery_status', '!=', 'full')], order='commitment_date, date_order')[:8]:
            promised = so.commitment_date or so.expected_date
            late = promised and promised.date() < today
            rows.append({'id': so.id, 'cells': [so.name, so.partner_id.name or '', self._money_text(so.amount_total),
                                                self._short_date(promised), {'text': 'Late' if late else 'On track', 'pill': 'bad' if late else 'good'},
                                                {'text': dict(so._fields['delivery_status'].selection).get(so.delivery_status) or 'Not started', 'pill': 'neutral'}]})
        table = self._tbl('Order book: not yet fully delivered', 'sale.order',
                          [('Order', 'start'), ('Customer', 'start'), ('Value', 'end'), ('Promised', 'start'), ('Schedule', 'start'), ('Delivery', 'start')],
                          rows, source='sale.order · delivery_status', empty='All confirmed orders are delivered.')
        self._axis_titles(cards, {'orders': ('Month', 'Order value'), 'funnel': ('Deals', 'Stage'), 'built': ('Month', 'Units'), 'rej': ('Month', 'Reject %'), 'tk': ('Month', 'Tickets')})
        return {'title': 'Management', 'accent': '#1a3a6b', 'intro': 'One page for the whole journey: win, build, ship, collect and support.',
                'kpis': kpis, 'cards': cards, 'table': table}
