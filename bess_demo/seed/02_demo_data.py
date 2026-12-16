"""Voltrak BESS demo - transactional demo data (Jul - Dec 2026).

Run (server stopped or running, no hooks involved):
    odoo-bin shell -c voltrak_bess.conf --no-http < seed/02_demo_data.py
To run only some stages put  STAGES = ['S0', 'S1']  on the first line of the input.

Everything is created through the normal Odoo flows (quote -> order -> RFQ -> receipt with QC ->
subcontract -> build with test steps -> delivery -> invoice -> payment -> ticket), with a moving
clock so the dashboards show six months of history. All names, GSTINs, serials are fictional.
Run it ONCE on a database that already has 01_company_setup.py and the module data.
"""
import datetime as dt
import random
import traceback

from odoo import Command, fields

random.seed(11)
try:
    STAGES
except NameError:
    STAGES = ['S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8', 'S9', 'S10', 'S11', 'S12']

D = dt.date
Lot, Line, PO, SO, MO = env['stock.lot'], env['stock.move.line'], env['purchase.order'], env['sale.order'], env['mrp.production']
INR = env.ref('base.INR')
_REAL_NOW, _REAL_TODAY = fields.Datetime.now, fields.Date.today


# ----------------------------------------------------------------------------- tiny helpers
def ts(d, h=10, m=0):
    return d if isinstance(d, dt.datetime) else dt.datetime(d.year, d.month, d.day, h, m, 0)


def at(d, h=10, m=0):
    """Move the clock (so create/confirm/done dates fall on the demo timeline)."""
    t = ts(d, h, m)
    fields.Datetime.now = staticmethod(lambda *a: t)
    fields.Date.today = staticmethod(lambda *a: t.date())
    env.cr._now = t
    return t


def P(code):
    p = env['product.product'].search([('default_code', '=', code)], limit=1)
    assert p, 'product %s missing' % code
    return p


def PT(name):
    p = env['res.partner'].search([('name', 'ilike', name)], limit=1)
    assert p, 'partner %s missing' % name
    return p


def make_lot(code, name):
    return Lot.create({'name': name, 'product_id': P(code).id, 'company_id': env.company.id})


def finish(res):
    """Answer any follow-up wizard (immediate transfer / backorder) a validate or mark-done may return."""
    guard = 0
    while isinstance(res, dict) and res.get('res_model') and guard < 4:
        guard += 1
        wiz = env[res['res_model']].with_context(**(res.get('context') or {})).create({})
        if hasattr(wiz, 'process'):
            res = wiz.process()
        elif hasattr(wiz, 'action_confirm'):
            res = wiz.action_confirm()
        elif hasattr(wiz, 'action_generate'):
            res = wiz.action_generate()
        else:
            raise RuntimeError('unhandled wizard %s' % res['res_model'])
    return res


def commit(msg=''):
    env.cr.commit()
    print('  committed', msg, flush=True)


QUAR = None


def quarantine_loc():
    global QUAR
    if QUAR is None:
        wh = env['stock.warehouse'].search([], limit=1)
        QUAR = env['stock.location'].search([('name', '=', 'Quarantine'), ('location_id', '=', wh.view_location_id.id)], limit=1) or \
            env['stock.location'].create({'name': 'Quarantine', 'usage': 'internal', 'location_id': wh.view_location_id.id})
    return QUAR


def stock_loc():
    return env['stock.warehouse'].search([], limit=1).lot_stock_id


def gst(kind):
    dom = [('name', '=', '18% GST P' if kind == 'P' else '18% GST S'), ('type_tax_use', '=', 'purchase' if kind == 'P' else 'sale')]
    return env['account.tax'].search(dom, limit=1)


def igst_s():
    return env['account.tax'].search([('name', '=', '18% IGST S'), ('type_tax_use', '=', 'sale')], limit=1)


# ----------------------------------------------------------------------------- receipts, QC, quarantine
def run_checks(pick, bad_lots=()):
    """Do every quality check of a receipt: pass, or fail for the lots named in bad_lots."""
    for c in pick.check_ids.filtered(lambda c: c.quality_state == 'none'):
        lot = c.move_line_id.lot_id
        if lot:
            c.lot_id = lot
        bad = bool(lot) and lot.name in bad_lots
        if c.point_id.test_type == 'measure':
            lo, hi = c.point_id.tolerance_min, c.point_id.tolerance_max
            mid = (lo + hi) / 2.0
            span = (hi - lo) / 2.0
            c.measure = (hi + span * 4) if bad else round(mid + random.uniform(-0.4, 0.4) * span, 3)
            c.do_measure()
        else:
            c.do_fail() if bad else c.do_pass()


def move_to_quarantine(lots, d):
    """Put failed lots physically on the Quarantine shelf so a build can never pick them."""
    at(d, 16)
    stock = stock_loc()
    for lot in lots:
        quant = env['stock.quant'].search([('lot_id', '=', lot.id), ('location_id', '=', stock.id), ('quantity', '>', 0)], limit=1)
        if not quant:
            continue
        pick = env['stock.picking'].create({
            'picking_type_id': env['stock.picking.type'].search([('code', '=', 'internal'), ('name', '=', 'Internal Transfers')], limit=1).id,
            'location_id': stock.id, 'location_dest_id': quarantine_loc().id, 'origin': 'QC hold ' + lot.name,
            'move_ids': [Command.create({'name': 'QC hold', 'product_id': lot.product_id.id, 'product_uom_qty': quant.quantity,
                                         'product_uom': lot.product_id.uom_id.id, 'location_id': stock.id, 'location_dest_id': quarantine_loc().id})]})
        pick.action_confirm()
        pick.move_line_ids.unlink()
        Line.create({'picking_id': pick.id, 'move_id': pick.move_ids.id, 'product_id': lot.product_id.id, 'lot_id': lot.id,
                     'quantity': quant.quantity, 'location_id': stock.id, 'location_dest_id': quarantine_loc().id})
        finish(pick.button_validate())


def return_to_vendor(pick, lots, d):
    """Send failed lots back to the vendor with a return transfer (vendor reject)."""
    at(d, 17)
    for lot in lots:
        quant = env['stock.quant'].search([('lot_id', '=', lot.id), ('location_id', '=', stock_loc().id), ('quantity', '>', 0)], limit=1)
        wiz = env['stock.return.picking'].with_context(active_id=pick.id, active_model='stock.picking').create({})
        for r in wiz.product_return_moves:
            r.quantity = quant.quantity if r.product_id == lot.product_id else 0
        wiz.product_return_moves.filtered(lambda r: not r.quantity).unlink()
        new = env['stock.picking'].browse(wiz.action_create_returns()['res_id'])
        new.action_confirm()
        new.move_line_ids.unlink()
        Line.create({'picking_id': new.id, 'move_id': new.move_ids[:1].id, 'product_id': lot.product_id.id, 'lot_id': lot.id,
                     'quantity': quant.quantity, 'location_id': new.location_id.id, 'location_dest_id': new.location_dest_id.id})
        finish(new.button_validate())


def receive(vendor, lines, order_d, receive_d, bad_lots=(), return_bad=True, group=None, validate=True, extra=None):
    """Raise a PO, receive it with lot/serial numbers, run the incoming QC, quarantine / return rejects.
    lines: dict(code, qty, lots=[(name, qty)]  or serials=[names], price=optional)"""
    v = PT(vendor)
    at(order_d)
    pol, cur = [], None
    for ln in lines:
        p = P(ln['code'])
        s = p.product_tmpl_id.seller_ids.filtered(lambda s: s.partner_id == v)[:1]
        cur = cur or s.currency_id or INR
        domestic = (s.currency_id or INR) == INR
        pol.append(Command.create({
            'product_id': p.id, 'product_qty': ln['qty'], 'price_unit': ln.get('price') or s.price,
            'date_planned': ts(receive_d), 'taxes_id': [Command.set(gst('P').ids if domestic else [])]}))
    vals = {'partner_id': v.id, 'currency_id': cur.id, 'date_order': ts(order_d), 'date_planned': ts(receive_d), 'order_line': pol}
    if group:
        vals['purchase_group_id'] = group.id
    vals.update(extra or {})
    po = PO.create(vals)
    if not validate:
        return po
    po.button_confirm()
    if po.state == 'to approve':
        po.button_approve()
    at(receive_d, 15)
    pick = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))[:1]
    for ln in lines:
        p = P(ln['code'])
        mls = pick.move_line_ids.filtered(lambda l: l.product_id == p)
        if p.tracking == 'serial':
            for ml, name in zip(mls, ln['serials']):
                ml.lot_id = make_lot(ln['code'], name)
        elif p.tracking == 'lot':
            first = True
            for name, q in ln['lots']:
                lot = make_lot(ln['code'], name)
                if first:
                    mls[0].write({'lot_id': lot.id, 'quantity': q})
                    first = False
                else:
                    Line.create({'picking_id': pick.id, 'move_id': mls[0].move_id.id, 'product_id': p.id, 'lot_id': lot.id, 'quantity': q,
                                 'location_id': mls[0].location_id.id, 'location_dest_id': mls[0].location_dest_id.id})
    run_checks(pick, bad_lots)
    finish(pick.button_validate())
    bad = Lot.search([('name', 'in', list(bad_lots))])
    if bad:
        (return_to_vendor if return_bad else move_to_quarantine)(*((pick, bad, receive_d) if return_bad else (bad, receive_d)))
    return po


# ----------------------------------------------------------------------------- subcontracting
def subcontract(vendor, code, serials, order_d, resupply_d, receive_d, bad_serials=(), receive_now=True):
    v = PT(vendor)
    p = P(code)
    n = len(serials)
    bom = env['mrp.bom'].search([('product_tmpl_id', '=', p.product_tmpl_id.id), ('type', '=', 'subcontract')], limit=1)
    s = p.product_tmpl_id.seller_ids.filtered(lambda s: s.partner_id == v)[:1]
    at(order_d)
    po = PO.create({'partner_id': v.id, 'date_order': ts(order_d), 'date_planned': ts(receive_d),
                    'order_line': [Command.create({'product_id': p.id, 'product_qty': n, 'price_unit': s.price, 'date_planned': ts(receive_d),
                                                   'taxes_id': [Command.set(gst('P').ids)]})]})
    po.button_confirm()
    if po.state == 'to approve':
        po.button_approve()
    # send the parts to the assembler (resupply), reserved from stock with their lot numbers
    at(resupply_d, 11)
    sloc = v.property_stock_subcontractor
    stock = stock_loc()
    rp = env['stock.picking'].create({
        'picking_type_id': env['stock.picking.type'].search([('name', '=', 'Resupply Subcontractor')], limit=1).id,
        'location_id': stock.id, 'location_dest_id': sloc.id, 'partner_id': v.id, 'origin': po.name,
        'move_ids': [Command.create({'name': 'Resupply', 'product_id': l.product_id.id, 'product_uom_qty': l.product_qty * n,
                                     'product_uom': l.product_uom_id.id, 'location_id': stock.id, 'location_dest_id': sloc.id})
                     for l in bom.bom_line_ids]})
    rp.action_confirm()
    rp.action_assign()
    if rp.state != 'assigned':
        raise RuntimeError('Resupply for %s not fully reserved: %s' % (code, rp.move_ids.filtered(lambda m: m.state != 'assigned').product_id.mapped('default_code')))
    finish(rp.button_validate())
    if not receive_now:
        return po
    # receive the finished boards
    at(receive_d, 15)
    rc = po.picking_ids.filtered(lambda r: r.picking_type_code == 'incoming' and r.state not in ('done', 'cancel'))[:1]
    for ml, name in zip(rc.move_line_ids, serials):
        ml.lot_id = make_lot(code, name)
    run_checks(rc, bad_serials)
    finish(rc.button_validate())
    bad = Lot.search([('name', 'in', list(bad_serials))])
    if bad:
        move_to_quarantine(bad, receive_d)
    return po


# ----------------------------------------------------------------------------- builds
def build(code, lot_name, d, bom=None, minutes=None, qc=None, origin=None, stop_at=None):
    """Confirm, reserve, run the work orders with their test steps and mark an MO done.
    qc: {'Insulation test': 42.0, ...} to force a measured value (a low value = fail)."""
    p = P(code)
    at(d, 9)
    bom = bom or env['mrp.bom'].search([('product_tmpl_id', '=', p.product_tmpl_id.id), ('type', '=', 'normal')], limit=1)
    mo = MO.create({'product_id': p.id, 'product_qty': 1, 'bom_id': bom.id, 'origin': origin or False})
    mo.action_confirm()
    mo.action_assign()
    if mo.reservation_state != 'assigned':
        raise RuntimeError('MO %s %s not reserved: %s' % (mo.name, code, mo.move_raw_ids.filtered(lambda m: m.state != 'assigned').product_id.mapped('default_code')))
    lot = make_lot(code, lot_name)
    mo.lot_producing_id = lot
    clock = ts(d, 9)
    for wo in mo.workorder_ids:
        at(clock)
        wo.button_start()
        for c in wo.check_ids:
            c.lot_id = lot
            if c.point_id.test_type == 'measure':
                val = (qc or {}).get(wo.name, round(random.uniform(900, 2600), 1))
                c.measure = val
                c.do_measure()
            elif (qc or {}).get(wo.name) == 'fail':
                c.do_fail()
            else:
                c.do_pass()
        if stop_at and wo.name == stop_at:
            return mo
        clock = clock + dt.timedelta(minutes=int(wo.duration_expected * random.uniform(0.9, 1.15)) + 5)
        at(clock)
        wo.button_finish()
    at(clock + dt.timedelta(minutes=10))
    mo.qty_producing = 1
    finish(mo.button_mark_done())
    return mo


# ----------------------------------------------------------------------------- sales / delivery / invoice
def make_so(partner, lines, d, user=None, pricelist=None, state='sale', template=None, opp=None, note=None, currency=None):
    at(d)
    vals = {'partner_id': partner.id, 'date_order': ts(d), 'user_id': (user or env.user).id,
            'order_line': [Command.create({'product_id': P(c).id, 'product_uom_qty': q}) for c, q in lines]}
    if pricelist:
        vals['pricelist_id'] = pricelist.id
    if template:
        vals['sale_order_template_id'] = template.id
        vals.pop('order_line')
        vals['order_line'] = [Command.create({'product_id': P(c).id, 'product_uom_qty': q}) for c, q in lines]
    if opp:
        vals['opportunity_id'] = opp.id
    so = SO.create(vals)
    for l in so.order_line:
        domestic = so.currency_id == INR
        taxes = (igst_s() if (partner.state_id and partner.state_id != env.company.state_id) else gst('S')) if domestic else env['account.tax']
        l.tax_id = [Command.set(taxes.ids)]
    if state == 'sent':
        so.action_quotation_sent()
    elif state in ('sale', 'cancel'):
        at(d, 14)
        so.action_confirm()
        if state == 'cancel':
            so._action_cancel()
    return so


def deliver(so, d, carrier_id, tracking):
    at(d, 12)
    pk = so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel'))
    pk.action_assign()
    if any(m.state != 'assigned' for m in pk.move_ids):
        raise RuntimeError('Delivery %s not reserved' % pk.name)
    pk.write({'carrier_id': carrier_id, 'carrier_tracking_ref': tracking, 'scheduled_date': ts(d, 12)})
    finish(pk.button_validate())
    return pk


def invoice(so, d, paid=None):
    """Post the GST invoice on date d; paid = list of (amount or None for full, date)."""
    at(d, 16)
    inv = so._create_invoices()
    inv.write({'invoice_date': d, 'date': d, 'invoice_date_due': d + dt.timedelta(days=30)})
    inv.action_post()
    for amount, pdate in (paid or []):
        at(pdate, 11)
        reg = env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create({
            'payment_date': pdate, 'amount': amount or inv.amount_residual})
        reg._create_payments()
    return inv


# ============================================================================= STAGES
def gstin(state_code, pan):
    """Fictional GSTIN with a valid check character (so Odoo's GSTIN validation accepts it)."""
    from stdnum import luhn
    base = '%s%s1Z' % (state_code, pan)
    return base + luhn.calc_check_digit(base, alphabet='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ')


def S0():
    """Users, customers, taxes on products, pricelists, quarantine shelf."""
    at(D(2026, 6, 25))
    # --- people (fictional) who own leads, orders, purchases, tickets
    gx = ['base.group_user', 'sales_team.group_sale_salesman_all_leads', 'purchase.group_purchase_user', 'stock.group_stock_user',
          'mrp.group_mrp_user', 'quality.group_quality_user', 'helpdesk.group_helpdesk_user', 'account.group_account_invoice',
          'bess_demo.group_bess_sales', 'bess_demo.group_bess_procurement', 'bess_demo.group_bess_stores', 'bess_demo.group_bess_production',
          'bess_demo.group_bess_quality', 'bess_demo.group_bess_aftersales', 'bess_demo.group_bess_finance']
    gids = [g.id for g in (env.ref(x, raise_if_not_found=False) for x in gx) if g]
    for name, login in (('Riya Sharma', 'riya.sharma'), ('Karan Mehta', 'karan.mehta'), ('Imran Qureshi', 'imran.qureshi'), ('Neha Iyer', 'neha.iyer')):
        if not env['res.users'].search([('login', '=', login)]):
            env['res.users'].with_context(no_reset_password=True).create({
                'name': name, 'login': login, 'email': login + '@voltrak-demo.example', 'groups_id': [Command.set(gids)]})
    sales_team = env['crm.team'].search([], limit=1)
    sales_team.member_ids = [Command.link(env['res.users'].search([('login', 'in', ('riya.sharma', 'karan.mehta'))]).ids[i]) for i in range(2)]
    # --- customers: state decides CGST+SGST vs IGST; fictional GSTINs
    india = env.ref('base.in')
    st = lambda code: env['res.country.state'].search([('country_id', '=', india.id), ('code', '=', code)], limit=1)
    existing = {'Sunrise Solar': ('RJ', '08', 'AAJCS4821K'), 'Western Grid': ('GJ', '24', 'AAACW7310P'),
                'Greenfield Telecom': ('MH', '27', 'AAHCG5532D'), 'Himalaya Hydro': ('PB', '03', 'AABCH6204M')}
    for key, (code, sc, pan) in existing.items():
        p = PT(key)
        p.write({'state_id': st(code).id, 'country_id': india.id, 'city': {'RJ': 'Jodhpur', 'GJ': 'Vadodara', 'MH': 'Pune', 'PB': 'Ludhiana'}[code],
                 'vat': gstin(sc, pan), 'l10n_in_gst_treatment': 'regular', 'customer_rank': 1})
    new = [('Deccan Renewable Energy Ltd', 'KA', '29', 'AAECD9087L', 'Hubballi'), ('Konkan Cold Storage Pvt Ltd', 'MH', '27', 'AAFCK3345R', 'Ratnagiri'),
           ('Anand Textile Mills Ltd', 'GJ', '24', 'AAACA2276G', 'Surat'), ('Punjab Dairy Cooperative', 'PB', '03', 'AAAAP1144Q', 'Amritsar')]
    for name, code, sc, pan, city in new:
        if not env['res.partner'].search([('name', '=', name)]):
            env['res.partner'].create({'name': name, 'is_company': True, 'customer_rank': 1, 'country_id': india.id, 'state_id': st(code).id, 'city': city,
                                       'vat': gstin(sc, pan), 'l10n_in_gst_treatment': 'regular', 'email': 'purchase@%s.example' % name.split()[0].lower()})
    uae = env.ref('base.ae')
    if not env['res.partner'].search([('name', '=', 'Desert Sun Energy LLC')]):
        env['res.partner'].create({'name': 'Desert Sun Energy LLC', 'is_company': True, 'customer_rank': 1, 'country_id': uae.id, 'city': 'Dubai',
                                   'l10n_in_gst_treatment': 'overseas', 'email': 'projects@desertsun.example'})
    # --- tax set-up on products: sale GST 18% for what we sell, purchase GST 18% for what we buy in India
    for t in env['product.template'].search([('default_code', '!=', False)]):
        vals = {}
        if t.sale_ok:
            vals['taxes_id'] = [Command.set(gst('S').ids)]
        if t.purchase_ok:
            vals['supplier_taxes_id'] = [Command.set(gst('P').ids)]
        t.write(vals)
    # --- pricelists: INR (default) and USD export
    pl = env['product.pricelist'].browse(2)
    pl.currency_id = INR
    pl.name = 'Domestic (INR)'
    if not env['product.pricelist'].search([('name', '=', 'Export (USD)')]):
        env['product.pricelist'].create({'name': 'Export (USD)', 'currency_id': env.ref('base.USD').id})
    quarantine_loc()
    team = env['helpdesk.team'].search([], limit=1)
    inprog = env['helpdesk.stage'].search([('name', '=', 'In Progress')], limit=1)
    SLA = env['helpdesk.sla']
    for prio, name, hours in (('1', 'Medium: first response in 24h', 24), ('2', 'High: first response in 8h', 8), ('3', 'Urgent: first response in 4h', 4)):
        if not SLA.search([('team_id', '=', team.id), ('priority', '=', prio)]):
            SLA.create({'name': name, 'team_id': team.id, 'priority': prio, 'stage_id': inprog.id, 'time': hours})


def S1():
    """CRM: 26 opportunities across the pipeline (6 become the won orders, 6 lost, rest open)."""
    team = env['crm.team'].search([], limit=1)
    users = {u.login: u for u in env['res.users'].search([('login', 'in', ('riya.sharma', 'karan.mehta'))])}
    riya, karan = users['riya.sharma'], users['karan.mehta']
    src = lambda n: env['utm.source'].search([('name', '=', n)], limit=1)
    rs = lambda n: env['crm.lost.reason'].search([('name', '=', n)], limit=1)
    stg = {s.name: s for s in env['crm.stage'].search([])}
    # (name, company, contact, source, revenue, stage, owner, created, closing, outcome, lost reason, priority)
    rows = [
        ('Sunrise Solar - 2 x 100 kWh, Jodhpur solar park', 'Sunrise Solar', 'Mahesh Rathore', 'Tender', 9100000, 'Proposition', riya, D(2026, 7, 14), D(2026, 8, 20), 'won', None, '3'),
        ('Western Grid - substation BESS 2 x 215 kWh', 'Western Grid', 'Pooja Desai', 'Channel Partner', 17500000, 'Proposition', karan, D(2026, 7, 22), D(2026, 9, 10), 'won', None, '3'),
        ('Greenfield Telecom - tower controller retrofit', 'Greenfield Telecom', 'Sandeep Kulkarni', 'Website', 480000, 'Proposition', riya, D(2026, 8, 20), D(2026, 9, 25), 'won', None, '1'),
        ('Himalaya Hydro - 215 kWh peak shaving', 'Himalaya Hydro', 'Gurpreet Sandhu', 'LinkedIn', 8900000, 'Proposition', karan, D(2026, 9, 15), D(2026, 10, 10), 'won', None, '2'),
        ('Deccan Renewable - 500 kWh solar co-located', 'Deccan Renewable Energy Ltd', 'Anita Hegde', 'Tender', 19800000, 'Proposition', riya, D(2026, 9, 28), D(2026, 10, 30), 'won', None, '3'),
        ('Desert Sun Energy - UAE 100 kWh pilot', 'Desert Sun Energy LLC', 'Omar Al Farsi', 'LinkedIn', 5000000, 'Proposition', karan, D(2026, 10, 8), D(2026, 11, 5), 'won', None, '2'),
        ('Konkan Cold Storage - 100 kWh backup', 'Konkan Cold Storage Pvt Ltd', 'Dinesh Naik', 'Website', 4800000, 'Proposition', riya, D(2026, 10, 30), D(2026, 12, 20), 'open', None, '2'),
        ('Anand Textile Mills - 215 kWh load shifting', 'Anand Textile Mills Ltd', 'Hetal Parikh', 'Search engine', 9400000, 'Proposition', karan, D(2026, 11, 8), D(2026, 12, 28), 'open', None, '2'),
        ('Punjab Dairy - 4 x Gridlink Pro + EMS Cloud', 'Punjab Dairy Cooperative', 'Harjit Bajwa', 'Channel Partner', 1450000, 'Qualified', riya, D(2026, 11, 26), D(2027, 1, 15), 'open', None, '1'),
        ('Malwa Agro Foods - 100 kWh', 'Malwa Agro Foods', 'Rakesh Jain', 'Website', 4700000, 'Qualified', riya, D(2026, 10, 12), D(2027, 1, 30), 'open', None, '1'),
        ('Coastal Ports Logistics - 215 kWh', 'Coastal Ports Logistics', 'Vikram Shetty', 'Tender', 9600000, 'Qualified', karan, D(2026, 10, 20), D(2027, 2, 15), 'open', None, '2'),
        ('Nilgiri Tea Estates - microgrid storage', 'Nilgiri Tea Estates', 'Latha Subramani', 'Search engine', 6200000, 'New', riya, D(2026, 11, 14), D(2027, 3, 1), 'open', None, '0'),
        ('Vindhya Cement - 500 kWh peak shaving', 'Vindhya Cement Works', 'Alok Dubey', 'Channel Partner', 20500000, 'Qualified', karan, D(2026, 9, 5), D(2027, 1, 20), 'open', None, '3'),
        ('Metro Transit Depot - EV charging buffer', 'Metro Transit Depot Authority', 'Shruti Banerjee', 'Tender', 11800000, 'Proposition', karan, D(2026, 11, 2), D(2027, 2, 28), 'open', None, '2'),
        ('Sahyadri Pharma Park - backup power', 'Sahyadri Pharma Park', 'Dr. Kiran Joshi', 'LinkedIn', 4900000, 'New', riya, D(2026, 12, 4), D(2027, 3, 15), 'open', None, '1'),
        ('Brahmaputra Hotels - 100 kWh', 'Brahmaputra Hotels', 'Bhaskar Das', 'Website', 4600000, 'New', riya, D(2026, 12, 9), D(2027, 3, 30), 'open', None, '0'),
        ('Thar Wind Collective - 500 kWh', 'Thar Wind Collective', 'Ishwar Choudhary', 'Tender', 21000000, 'Qualified', karan, D(2026, 11, 18), D(2027, 2, 10), 'open', None, '3'),
        ('Ganga Textile Cluster - 215 kWh', 'Ganga Textile Cluster', 'Sunil Agarwal', 'Channel Partner', 9300000, 'New', karan, D(2026, 12, 11), D(2027, 3, 20), 'open', None, '1'),
        ('Kaveri Data Centre - UPS replacement', 'Kaveri Data Centre', 'Naveen Rao', 'LinkedIn', 12400000, 'Proposition', riya, D(2026, 10, 25), D(2027, 1, 25), 'open', None, '2'),
        ('Greenfield Telecom - 2 x 100 kWh (tower farm)', 'Greenfield Telecom', 'Sandeep Kulkarni', 'Website', 9200000, 'Proposition', riya, D(2026, 8, 10), D(2026, 9, 1), 'lost', 'Went with a competitor', '2'),
        ('Odisha Steel Works - 500 kWh', 'Odisha Steel Works', 'Prakash Mohanty', 'Tender', 20000000, 'Qualified', karan, D(2026, 8, 25), D(2026, 10, 1), 'lost', 'Budget not approved', '2'),
        ('Chhattisgarh Mines - 215 kWh', 'Chhattisgarh Mines Ltd', 'Rohit Tiwari', 'Channel Partner', 9100000, 'Proposition', karan, D(2026, 9, 12), D(2026, 10, 25), 'lost', 'Price too high', '1'),
        ('Himachal Orchards - 100 kWh', 'Himachal Orchards Society', 'Meena Thakur', 'Website', 4400000, 'Qualified', riya, D(2026, 9, 30), D(2026, 11, 10), 'lost', 'Spec not met', '0'),
        ('Assam Tea Cooperative - 215 kWh', 'Assam Tea Cooperative', 'Dibya Gogoi', 'Search engine', 8800000, 'Qualified', riya, D(2026, 10, 15), D(2026, 11, 30), 'lost', 'Went with a competitor', '1'),
        ('Telangana Rice Mills - 100 kWh', 'Telangana Rice Mills', 'Srinivas Reddy', 'Website', 4500000, 'New', karan, D(2026, 11, 5), D(2026, 12, 8), 'lost', 'Too expensive', '0'),
    ]
    for name, comp, contact, source, rev, stage, owner, created, closing, outcome, lost, prio in rows:
        at(created)
        partner = env['res.partner'].search([('name', '=', comp)], limit=1)
        vals = {'name': name, 'type': 'opportunity', 'user_id': owner.id, 'team_id': team.id, 'expected_revenue': rev, 'stage_id': stg[stage].id,
                'source_id': src(source).id, 'priority': prio, 'date_deadline': closing, 'contact_name': contact,
                'email_from': contact.split()[-1].lower() + '@' + ''.join(c for c in comp.lower() if c.isalnum())[:14] + '.example'}
        if partner:
            vals['partner_id'] = partner.id
        else:
            vals['partner_name'] = comp
        lead = env['crm.lead'].create(vals)
        if outcome == 'lost':
            at(closing - dt.timedelta(days=4))
            lead.action_set_lost(lost_reason_id=rs(lost).id)


def S2():
    """Procurement: RFQ comparison, receipts with incoming QC, rejects returned, approvals, late and pending POs."""
    # -- cells: three vendors asked (RFQ comparison group); two chosen, one declined
    grp = env['purchase.order.group'].create({})
    receive('Pune Lithium', [dict(code='CELL-280', qty=800, lots=[('PLC-2607-A', 800)])], D(2026, 7, 1), D(2026, 7, 11), group=grp)
    receive('Shenzhen VoltCell', [dict(code='CELL-280', qty=600, lots=[('SVC-2607-A', 500), ('SVC-2607-B', 100)])], D(2026, 7, 1), D(2026, 7, 29),
            group=grp, bad_lots=('SVC-2607-B',))
    declined = receive('Hefei Anode', [dict(code='CELL-280', qty=600)], D(2026, 7, 1), D(2026, 7, 30), group=grp, validate=False)
    at(D(2026, 7, 2))
    declined.button_cancel()
    commit('cells')
    # -- chips
    receive('Hong Kong Silicon', [dict(code='IC-MCU32', qty=100, lots=[('MCU-HK-2607', 100)]), dict(code='IC-CAN485', qty=500, lots=[('CAN-HK-2607', 500)]),
                                  dict(code='IC-MON16', qty=200, lots=[('MON-HK-2607', 200)]), dict(code='IC-SOC-AI', qty=50, lots=[('SOC-HK-2607', 50)])],
            D(2026, 7, 3), D(2026, 7, 21))
    receive('Shenzhen ChipLink', [dict(code='IC-MCU32', qty=100, lots=[('MCU-SZ-2608', 100)])], D(2026, 7, 5), D(2026, 8, 3), bad_lots=('MCU-SZ-2608',))
    receive('Bengaluru Semiconductors', [dict(code='MOD-4G', qty=30, lots=[('MOD4G-BLR-2607', 30)])], D(2026, 7, 5), D(2026, 7, 12))
    receive('Bengaluru Semiconductors', [dict(code='IC-MCU32', qty=50, lots=[('MCU-BLR-2608', 50)])], D(2026, 8, 6), D(2026, 8, 13))
    commit('chips')
    # -- bare PCBs
    receive('Chennai Circuits', [dict(code='PCB-BMS-6L', qty=25, lots=[('PCBB-CH-2607', 25)]), dict(code='PCB-PRO-6L', qty=12, lots=[('PCBP-CH-2607', 12)]),
                                 dict(code='PCB-NODE-4L', qty=25, lots=[('PCBN-CH-2607', 25)]), dict(code='PCB-MINI-4L', qty=25, lots=[('PCBM-CH-2607', 25)]),
                                 dict(code='PCB-EDGE-8L', qty=10, lots=[('PCBE-CH-2607', 10)])], D(2026, 7, 6), D(2026, 7, 18))
    receive('Dongguan BoardWorks', [dict(code='PCB-PRO-6L', qty=50, lots=[('PCBP-DG-2607', 50)])], D(2026, 7, 6), D(2026, 7, 30), bad_lots=('PCBP-DG-2607',))
    commit('pcbs')
    # -- mechanical and power parts (large POs go through the 2-step approval)
    receive('Rajkot Fabricators', [dict(code='HOUS-DIN', qty=50), dict(code='KIT-BUSBAR', qty=80), dict(code='ENCL-IP55', qty=12),
                                   dict(code='KIT-FIRE', qty=12), dict(code='KIT-HARN', qty=12)], D(2026, 7, 8), D(2026, 7, 22))
    receive('Delta Power', [dict(code='PSU-24V', qty=20),
                            dict(code='PCS-50', qty=12, serials=['DPC50-26-%04d' % i for i in range(1, 13)]),
                            dict(code='COOL-10', qty=8, serials=['CU10-26-%04d' % i for i in range(1, 9)])], D(2026, 7, 8), D(2026, 8, 7))
    commit('mechanical')
    # -- second MCU batch from the cheap vendor fails again (repeat failure inside 90 days -> corrective action)
    receive('Shenzhen ChipLink', [dict(code='IC-MCU32', qty=100, lots=[('MCU-SZ-2610', 100)])], D(2026, 9, 28), D(2026, 10, 19), bad_lots=('MCU-SZ-2610',))
    commit('second MCU reject')
    # -- December restock, a late import and open RFQs
    receive('Pune Lithium', [dict(code='CELL-280', qty=400, lots=[('PLC-2612-B', 400)])], D(2026, 12, 1), D(2026, 12, 12))
    late = receive('Wuxi PowerTech', [dict(code='PCS-50', qty=6, serials=['WPT50-26-%04d' % i for i in range(1, 7)])], D(2026, 11, 20), D(2026, 12, 4), validate=False)
    at(D(2026, 11, 21))
    late.button_confirm()
    if late.state == 'to approve':
        late.button_approve()
    transit = receive('Delta Power', [dict(code='COOL-10', qty=2, serials=['CU10-26-0009', 'CU10-26-0010'])], D(2026, 12, 10), D(2026, 12, 28), validate=False)
    at(D(2026, 12, 10))
    transit.button_confirm()
    approval = receive('Delta Power', [dict(code='PCS-50', qty=4, serials=['DPC50-26-0013', 'DPC50-26-0014', 'DPC50-26-0015', 'DPC50-26-0016'])],
                       D(2026, 12, 15), D(2027, 1, 20), validate=False)
    approval.write({'state': 'to approve'})
    rfq = receive('Bengaluru Semiconductors', [dict(code='IC-SOC-AI', qty=20)], D(2026, 12, 14), D(2026, 12, 30), validate=False)
    rfq2 = receive('Pune Lithium', [dict(code='CELL-280', qty=500)], D(2026, 12, 15), D(2027, 1, 5), validate=False)
    rfq2.write({'state': 'sent'})


def S3():
    """PCBA boards come back from the contract assembler (subcontracting) with the chip lots inside."""
    subcontract('Pragati EMS', 'PCBA-BMS', ['BMS26-%04d' % i for i in range(1, 10)], D(2026, 7, 25), D(2026, 8, 10), D(2026, 8, 24), bad_serials=('BMS26-0009',))
    subcontract('Pragati EMS', 'PCBA-PRO', ['PRO26-%04d' % i for i in range(1, 12)], D(2026, 7, 25), D(2026, 8, 11), D(2026, 8, 26), bad_serials=('PRO26-0011',))
    subcontract('Pragati EMS', 'PCBA-NODE', ['NODE26-%04d' % i for i in range(1, 9)], D(2026, 8, 3), D(2026, 8, 18), D(2026, 9, 1))
    subcontract('Pragati EMS', 'PCBA-EDGE', ['EDGE26-%04d' % i for i in range(1, 5)], D(2026, 8, 3), D(2026, 8, 20), D(2026, 9, 4))
    subcontract('Pragati EMS', 'PCBA-MINI', ['MINI26-%04d' % i for i in range(1, 5)], D(2026, 8, 3), D(2026, 8, 20), D(2026, 9, 4))


def S4():
    """Gridlink controllers: boxing + firmware flash (sub-assembly MOs)."""
    plan = [('GL-PRO', 'GLP26-%04d', 10, D(2026, 9, 8)), ('GL-NODE', 'GLN26-%04d', 8, D(2026, 9, 14)),
            ('GL-EDGE', 'GLE26-%04d', 4, D(2026, 9, 18)), ('GL-MINI', 'GLM26-%04d', 4, D(2026, 9, 22))]
    for code, pat, n, start in plan:
        d = start
        for i in range(1, n + 1):
            while d.weekday() >= 5:
                d += dt.timedelta(days=1)
            build(code, pat % i, d, origin='Stock build')
            d += dt.timedelta(days=1 if i % 3 else 2)
        commit(code)


def S5():
    """Quotes and sales orders for the customers (won leads close here)."""
    riya, karan = (env['res.users'].search([('login', '=', l)], limit=1) for l in ('riya.sharma', 'karan.mehta'))
    tpl = env['sale.order.template'].search([], limit=1)
    usd = env['product.pricelist'].search([('name', '=', 'Export (USD)')], limit=1)
    lead = lambda key: env['crm.lead'].search([('name', 'ilike', key), ('active', 'in', (True, False))], limit=1)

    def won(so, key, d):
        l = lead(key)
        so.opportunity_id = l
        at(d, 15)
        l.action_set_won()

    so = make_so(PT('Sunrise Solar'), [('BESS-100', 2), ('SVC-INST', 1)], D(2026, 8, 12), riya, opp=lead('Sunrise Solar - 2 x'))
    won(so, 'Sunrise Solar - 2 x', D(2026, 8, 12))
    so = make_so(PT('Western Grid'), [('BESS-215', 2), ('SVC-INST', 1)], D(2026, 9, 3), karan, template=tpl)
    won(so, 'Western Grid - substation', D(2026, 9, 3))
    so = make_so(PT('Greenfield Telecom'), [('GL-EDGE', 3), ('GL-MINI', 3)], D(2026, 9, 20), riya)
    won(so, 'Greenfield Telecom - tower controller', D(2026, 9, 20))
    so = make_so(PT('Himalaya Hydro'), [('BESS-215', 1), ('SVC-INST', 1)], D(2026, 10, 5), karan)
    won(so, 'Himalaya Hydro', D(2026, 10, 5))
    so = make_so(PT('Deccan Renewable'), [('BESS-500', 1), ('SVC-INST', 1)], D(2026, 10, 22), riya)
    won(so, 'Deccan Renewable', D(2026, 10, 22))
    so = make_so(PT('Desert Sun'), [('BESS-100', 1)], D(2026, 10, 30), karan, pricelist=usd)
    won(so, 'Desert Sun', D(2026, 10, 30))
    # open quotes and one that was lost
    make_so(PT('Konkan Cold'), [('BESS-100', 1), ('SVC-INST', 1)], D(2026, 11, 3), riya, state='sent', opp=lead('Konkan Cold'))
    make_so(PT('Anand Textile'), [('BESS-215', 1), ('SVC-INST', 1)], D(2026, 11, 12), karan, state='sent', template=tpl, opp=lead('Anand Textile'))
    make_so(PT('Punjab Dairy'), [('GL-PRO', 4)], D(2026, 12, 2), riya, state='draft', opp=lead('Punjab Dairy'))
    make_so(PT('Greenfield Telecom'), [('BESS-100', 2)], D(2026, 8, 18), riya, state='cancel', opp=lead('Greenfield Telecom - 2 x'))


def S6():
    """Rack modules (cells inside), then the cabinets with insulation / burn-in / EOL tests."""
    d = D(2026, 10, 5)
    for i in range(1, 74):
        while d.weekday() >= 5:
            d += dt.timedelta(days=1)
        build('MOD-143', 'M143-26-%04d' % i, d, origin='Stock build')
        if i % 4 == 0:
            d += dt.timedelta(days=1)
        if i % 20 == 0:
            commit('modules %s' % i)
    commit('modules')
    so = lambda key: SO.search([('partner_id.name', 'ilike', key), ('state', '=', 'sale')], limit=1)
    cabs = [('BESS-100', 'BESS100-26-0001', D(2026, 10, 20), 'S'), ('BESS-100', 'BESS100-26-0002', D(2026, 10, 21), 'S'),
            ('BESS-215', 'BESS215-26-0001', D(2026, 10, 30), 'S'), ('BESS-100', 'BESS100-26-0003', D(2026, 11, 4), 'Stock'),
            ('BESS-215', 'BESS215-26-0002', D(2026, 11, 6), 'S'), ('BESS-100', 'BESS100-26-0004', D(2026, 11, 18), 'S')]
    for code, lot, d, org in cabs:
        build(code, lot, d, origin='Order build' if org == 'S' else 'Stock build')
        commit(lot)
    # the third 215 kWh cabinet (Himalaya Hydro) is on the floor: insulation test came out low
    build('BESS-215', 'BESS215-26-0003', D(2026, 12, 14), origin=so('Himalaya').name, qc={'Insulation test': 340.0}, stop_at='Insulation test')
    commit('WIP cabinet')
    for i, d in enumerate((D(2026, 12, 7), D(2026, 12, 8), D(2026, 12, 9), D(2026, 12, 10), D(2026, 12, 11)), 74):
        build('MOD-143', 'M143-26-%04d' % i, d, origin='Stock build')
    commit('December modules')


def S7():
    """Deliveries (Shiprocket / Delhivery), GST invoices and payments."""
    so = lambda key: SO.search([('partner_id.name', 'ilike', key), ('state', '=', 'sale')], limit=1)
    # controllers by Shiprocket
    s3 = so('Greenfield')
    deliver(s3, D(2026, 10, 10), 2, 'SRK5530018823')
    invoice(s3, D(2026, 10, 10), paid=[(120000.0, D(2026, 10, 28))])        # the rest stays unpaid and overdue
    # two 100 kWh cabinets, Delhivery freight
    s1 = so('Sunrise')
    deliver(s1, D(2026, 10, 28), 4, 'DLV7710245531')
    invoice(s1, D(2026, 10, 28), paid=[(None, D(2026, 11, 20))])
    # two 215 kWh cabinets
    s2 = so('Western Grid')
    deliver(s2, D(2026, 11, 25), 4, 'DLV7710318742')
    inv = invoice(s2, D(2026, 11, 25))
    env.cr.execute("UPDATE account_move SET invoice_date_due = '2026-12-10' WHERE id = %s", (inv.id,))
    env.cr.execute("UPDATE account_move_line SET date_maturity = '2026-12-10' WHERE move_id = %s AND date_maturity IS NOT NULL", (inv.id,))
    inv.invalidate_recordset()
    at(D(2026, 12, 5), 11)
    env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create(
        {'payment_date': D(2026, 12, 5), 'amount': round(inv.amount_total * 0.6, 2)})._create_payments()
    # export cabinet in USD
    s6 = so('Desert Sun')
    deliver(s6, D(2026, 12, 5), 4, 'DLV7710402219')
    invoice(s6, D(2026, 12, 5))
    # stamp serial warranty start from the delivery date (the stamp uses the real clock)
    for lot in Lot.search([('vt_delivery_date', '!=', False)]):
        out = Line.search([('lot_id', '=', lot.id), ('picking_id.picking_type_code', '=', 'outgoing'), ('state', '=', 'done')], order='date desc', limit=1)
        if out:
            lot.vt_delivery_date = out.date.date()
        inc = Line.search([('lot_id', '=', lot.id), ('picking_id.picking_type_code', '=', 'incoming'), ('state', '=', 'done')], order='date asc', limit=1)
        if inc:
            lot.vt_receipt_date = inc.date.date()
    # retrofit pilot controllers carry a short warranty (so the warranty cards have something to show)
    for code, months in (('GL-EDGE', 4), ('GL-MINI', 8)):
        Lot.search([('product_id.default_code', '=', code), ('vt_customer_id', '!=', False)]).write({'vt_warranty_months': months})
    for lot in Lot.search([('vt_receipt_date', '!=', False), ('vt_delivery_date', '=', False)]):
        inc = Line.search([('lot_id', '=', lot.id), ('picking_id.picking_type_code', '=', 'incoming'), ('state', '=', 'done')], order='date asc', limit=1)
        if inc:
            lot.vt_receipt_date = inc.date.date()


def S8():
    """Software (EMS) and AMC subscriptions with their first invoices."""
    plans = {p.billing_period_unit: p for p in env['sale.subscription.plan'].search([], order='id')}
    rows = [('Sunrise Solar', 'EMS-CLOUD', 'month', D(2026, 10, 28)), ('Western Grid', 'EMS-ENT', 'year', D(2026, 11, 25)),
            ('Greenfield Telecom', 'EMS-CLOUD', 'month', D(2026, 10, 15)), ('Himalaya Hydro', 'EMS-CLOUD', 'month', D(2026, 12, 1)),
            ('Sunrise Solar', 'AMC-BESS', 'year', D(2026, 11, 1))]
    for name, code, unit, d in rows:
        at(d)
        so = SO.create({'partner_id': PT(name).id, 'date_order': ts(d), 'plan_id': plans[unit].id, 'start_date': d,
                        'order_line': [Command.create({'product_id': P(code).id, 'product_uom_qty': 1, 'tax_id': [Command.set(gst('S').ids)]})]})
        so.action_confirm()
        inv = so._create_invoices()
        inv.write({'invoice_date': d, 'date': d})
        inv.action_post()
        at(d + dt.timedelta(days=5), 11)
        env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).create(
            {'payment_date': d + dt.timedelta(days=5), 'amount': inv.amount_residual})._create_payments()


def S9():
    """After-sales: tickets on delivered serials, repeat failure -> corrective action -> ECO."""
    team = env['helpdesk.team'].search([], limit=1)
    stg = {s.name: s for s in env['helpdesk.stage'].search([])}
    neha = env['res.users'].search([('login', '=', 'neha.iyer')], limit=1)
    imran = env['res.users'].search([('login', '=', 'imran.qureshi')], limit=1)
    delivered = lambda code: Lot.search([('product_id.default_code', '=', code), ('vt_customer_id', '!=', False)], order='name')
    cabs100, cabs215, edge, mini = delivered('BESS-100'), delivered('BESS-215'), delivered('GL-EDGE'), delivered('GL-MINI')
    # (title, lot, failed part, priority, created, final stage, closed on, owner)
    rows = [
        ('Gridlink Edge goes offline after a power cycle', edge[0], 'PCBA-EDGE', '2', D(2026, 11, 8), 'Solved', D(2026, 11, 9), neha),
        ('Gridlink Mini loses 4G signal at night', mini[0], 'MOD-4G', '1', D(2026, 11, 11), 'Solved', D(2026, 11, 14), neha),
        ('Cabinet A: BMS reports cell imbalance alarm', cabs100[0], 'PCBA-BMS', '3', D(2026, 11, 12), 'Solved', D(2026, 12, 1), neha),
        ('Cabinet B: BMS board resets by itself', cabs215[0], 'PCBA-BMS', '3', D(2026, 12, 3), 'In Progress', None, neha),
        ('Cooling unit alarm on cabinet A', cabs100[1], 'COOL-10', '2', D(2026, 12, 9), 'On Hold', None, imran),
        ('Request: firmware update for EMS gateway', edge[1], None, '0', D(2026, 12, 2), 'Solved', D(2026, 12, 4), neha),
        ('Gridlink Edge time-sync drift', edge[2], 'PCBA-EDGE', '1', D(2026, 12, 11), 'New', None, neha),
        ('Schedule first AMC visit', cabs100[0], None, '1', D(2026, 12, 13), 'New', None, imran),
        ('PCS fan noise at full load', cabs215[1], 'PCS-50', '2', D(2026, 12, 1), 'New', None, imran),
    ]
    for title, lot, part, prio, created, final, closed, owner in rows:
        at(created, 11)
        t = env['helpdesk.ticket'].create({
            'name': title, 'team_id': team.id, 'partner_id': lot.vt_customer_id.id, 'product_id': lot.product_id.id, 'lot_id': lot.id,
            'priority': prio, 'user_id': owner.id, 'description': 'Raised by the customer on the support line.',
            'vt_failed_part_id': P(part).id if part else False})
        if final != 'New':
            at(created + dt.timedelta(hours=6))
            t.stage_id = stg['In Progress'].id
        if final == 'Solved':
            at(ts(closed, 16))
            t.stage_id = stg['Solved'].id
        elif final == 'On Hold':
            at(created + dt.timedelta(days=1))
            t.stage_id = stg['On Hold'].id
    # the BMS board failed in two cabinets -> a corrective action exists; send it to engineering as an ECO
    at(D(2026, 12, 8), 10)
    ca = env['vt.corrective.action'].search([('product_id.default_code', '=', 'PCBA-BMS')], limit=1)
    if ca:
        ca.action_raise_eco()
        stages = env['mrp.eco.stage'].search([('type_ids', 'in', ca.eco_id.type_id.id)], order='sequence')
        if len(stages) > 1:
            ca.eco_id.stage_id = stages[1]
        ca.eco_id.note = '<p>BMS board Rev A shows random resets in two field units. Rev B: add watchdog circuit and a second supply filter.</p>'


def S10():
    """Shortage check for the 500 kWh order -> RFQs to three vendors per short part; MO waits for material."""
    so = SO.search([('partner_id.name', 'ilike', 'Deccan'), ('state', '=', 'sale')], limit=1)
    at(D(2026, 10, 23), 11)
    wiz = env['vt.shortage.wizard'].create({'order_id': so.id})
    wiz._load_lines()
    print('  shortage lines:', len(wiz.line_ids), 'short:', wiz.shortage_count, 'promise:', wiz.promise_date)
    wiz.action_raise_rfq()
    at(D(2026, 10, 24), 9)
    mo = MO.create({'product_id': P('BESS-500').id, 'product_qty': 1, 'origin': so.name,
                    'bom_id': env['mrp.bom'].search([('product_tmpl_id', '=', P('BESS-500').product_tmpl_id.id), ('type', '=', 'normal')], limit=1).id})
    mo.action_confirm()
    mo.action_assign()


def S11():
    """Tidy the dates (clock effects) and add the quality alerts the quality dashboard lists."""
    cr = env.cr
    cr.execute("""UPDATE stock_picking SET scheduled_date = date_done WHERE state = 'done' AND date_done IS NOT NULL AND scheduled_date > date_done""")
    cr.execute("""UPDATE stock_move m SET date = p.date_done FROM stock_picking p WHERE m.picking_id = p.id AND p.state = 'done' AND m.date > p.date_done""")
    cr.execute("""UPDATE mrp_production SET date_start = date_finished - interval '1 day' WHERE state = 'done' AND date_finished IS NOT NULL AND date_start > date_finished""")
    # work-order times: expected duration with a small spread, ending when the MO finished
    cr.execute("""SELECT w.id, w.duration_expected, p.date_finished FROM mrp_workorder w JOIN mrp_production p ON p.id = w.production_id
                  WHERE w.state = 'done' AND p.date_finished IS NOT NULL ORDER BY w.production_id, w.id""")
    for wid, exp, end in cr.fetchall():
        dur = round((exp or 30) * random.uniform(0.9, 1.15), 2)
        cr.execute("UPDATE mrp_workorder SET duration = %s, date_start = %s::timestamp - (%s || ' minutes')::interval, date_finished = %s WHERE id = %s",
                   (dur, end, dur, end, wid))
        cr.execute("UPDATE mrp_workcenter_productivity SET duration = %s, date_start = %s::timestamp - (%s || ' minutes')::interval, date_end = %s WHERE workorder_id = %s",
                   (dur, end, dur, end, wid))
    for ca in env['vt.corrective.action'].search([('vendor_id', '=', False)]):
        ca.sudo().vendor_id = ca.lot_id.vt_vendor_id or ca.product_id.seller_ids[:1].partner_id
    # quality alerts for the failures
    Alert = env['quality.alert']
    team = env['quality.alert.team'].search([], limit=1)
    stage = env['quality.alert.stage'].search([], order='sequence')
    fails = env['quality.check'].search([('quality_state', '=', 'fail')], order='control_date')
    for i, ch in enumerate(fails):
        at(ch.control_date or D(2026, 11, 1))
        a = Alert.create({'name': 'Failed: %s' % (ch.title or ch.name), 'product_id': ch.product_id.id, 'product_tmpl_id': ch.product_id.product_tmpl_id.id,
                          'lot_id': (ch.lot_id or ch.move_line_id.lot_id).id, 'team_id': team.id, 'user_id': env.user.id, 'check_id': ch.id,
                          'description': 'Raised from the failed quality check.'})
        if stage and ch.control_date and ch.control_date < dt.datetime(2026, 11, 20):
            a.stage_id = stage[-1].id if i % 2 else stage[min(1, len(stage) - 1)].id


def S12():
    """Vendor bills (INR / USD / CNY) with payments, an order ready to ship, PCBA still at the assembler."""
    for po in PO.search([('state', '=', 'purchase')], order='id'):
        done = po.picking_ids.filtered(lambda p: p.state == 'done' and p.picking_type_code == 'incoming')
        if not done or not any(l.qty_received > 0 for l in po.order_line):
            continue
        rd = done.sorted('date_done')[-1].date_done.date()
        bill_d = rd + dt.timedelta(days=1)
        at(bill_d, 12)
        po.action_create_invoice()
        for bill in po.invoice_ids.filtered(lambda b: b.state == 'draft'):
            bill.write({'invoice_date': bill_d, 'date': bill_d, 'invoice_date_due': bill_d + dt.timedelta(days=30),
                        'ref': 'VB-%s-%s' % (po.partner_id.id, po.id)})
            bill.action_post()
            if rd < D(2026, 10, 25):
                pay_d = bill_d + dt.timedelta(days=random.choice((12, 20, 28)))
                at(pay_d, 11)
                env['account.payment.register'].with_context(active_model='account.move', active_ids=bill.ids).create(
                    {'payment_date': pay_d, 'amount': bill.amount_residual})._create_payments()
    # Konkan Cold Storage accepts the quote: a finished 100 kWh cabinet is waiting in stock -> ready to ship
    so = SO.search([('partner_id.name', 'ilike', 'Konkan'), ('state', '=', 'sent')], limit=1)
    at(D(2026, 12, 14), 11)
    so.action_confirm()
    lead = so.opportunity_id
    if lead:
        lead.action_set_won()
    so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing').action_assign()
    # six Node boards are at the assembler right now
    subcontract('Pragati EMS', 'PCBA-NODE', ['NODE26-%04d' % i for i in range(9, 15)], D(2026, 12, 5), D(2026, 12, 8), D(2026, 12, 20), receive_now=False)


# ============================================================================= RUN
ORDER = ['S0', 'S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8', 'S9', 'S10', 'S12', 'S11']
for name in ORDER:
    if name not in STAGES:
        continue
    print('== %s: %s' % (name, (globals()[name].__doc__ or '').strip().splitlines()[0]), flush=True)
    try:
        globals()[name]()
        env.cr.commit()
    except Exception:
        traceback.print_exc()
        env.cr.rollback()
        print('!! stage %s failed - stopped (earlier stages are saved)' % name)
        break
fields.Datetime.now, fields.Date.today = _REAL_NOW, _REAL_TODAY
print('DONE stages', STAGES)
