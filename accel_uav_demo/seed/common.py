# Shared helpers for the seed stages (run through `odoo shell`, see ../setup_demo.sh)
import datetime as _dt
from stdnum.in_ import gstin as _gstin
from odoo import Command, fields

env = env(su=True)
TODAY = fields.Date.today()
def days(n): return TODAY + _dt.timedelta(days=n)
def dt(n, h=10): return _dt.datetime.combine(days(n), _dt.time(h, 0))

def ref(x): return env.ref(x)
def gst(state_code, pan='AABCA1234F'):
    """Valid-format GSTIN with a correct check digit (fictional PAN)."""
    base = '%s%s1Z' % (state_code, pan)
    chars = '0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ'
    total = 0
    for i, ch in enumerate(base):
        v = chars.index(ch) * (1 if i % 2 == 0 else 2)
        total += v // 36 + v % 36
    return base + chars[(36 - total % 36) % 36]
def one(model, domain, **create):
    rec = env[model].search(domain, limit=1)
    return rec or (env[model].create(create) if create else rec)
def commit():
    env.cr.commit()
    env.invalidate_all()

import base64 as _b64, struct as _st, zlib as _zl

def make_pdf(title, lines):
    """Tiny dependency-free PDF (dummy engineering / test documents for the demo)."""
    def esc(s): return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)').encode('latin-1', 'replace').decode('latin-1')
    content = ['BT /F1 16 Tf 50 790 Td (%s) Tj ET' % esc(title)]
    y = 760
    for ln in lines:
        content.append('BT /F1 10 Tf 50 %d Td (%s) Tj ET' % (y, esc(ln)))
        y -= 16
    stream = '\n'.join(content)
    objs = ['<< /Type /Catalog /Pages 2 0 R >>', '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
            '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
            '<< /Length %d >>\nstream\n%s\nendstream' % (len(stream), stream),
            '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>']
    out, offs = '%PDF-1.4\n', []
    for i, o in enumerate(objs, 1):
        offs.append(len(out)); out += '%d 0 obj\n%s\nendobj\n' % (i, o)
    x = len(out)
    out += 'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1) + ''.join('%010d 00000 n \n' % o for o in offs)
    out += 'trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF' % (len(objs) + 1, x)
    return out.encode('latin-1')

def make_png(r=40, g=90, b=160, w=240, h=140):
    raw = b''.join(b'\x00' + bytes((r + (x * 60 // w), g + (y * 60 // h), b)) * 1 for y in range(h) for x in range(w)) if False else \
        b''.join(b'\x00' + b''.join(bytes((min(255, r + x * 80 // w), min(255, g + y * 80 // h), b)) for x in range(w)) for y in range(h))
    def ch(t, d):
        c = _st.pack('>I', len(d)) + t + d
        return c + _st.pack('>I', _zl.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', _st.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ch(b'IDAT', _zl.compress(raw)) + ch(b'IEND', b'')

def attach(name, data, model=None, res_id=None, mimetype=None):
    vals = {'name': name, 'raw': data}
    if model:
        vals.update(res_model=model, res_id=res_id)
    if mimetype:
        vals['mimetype'] = mimetype
    return env['ir.attachment'].create(vals)

def user(login): return env['res.users'].search([('login', '=', login + '@accel-demo.com')], limit=1)
def lot_names(prod, n, tag=None):
    start = env['stock.lot'].search_count([('product_id', '=', prod.id)]) + 1
    return ['%s-26-%04d' % (tag or prod.default_code, start + i) for i in range(n)]
def variant(tmpl, *names):
    return tmpl.product_variant_ids.filtered(lambda p: set(p.product_template_variant_value_ids.mapped('name')) == set(names))[:1]

# ---------- manufacturing helpers ----------
def wh(code): return env['stock.warehouse'].search([('code', '=', code)], limit=1)
def wloc(code, name):
    w = wh(code)
    return env['stock.location'].search([('name', '=', name), ('location_id', '=', w.lot_stock_id.id)], limit=1)

def supply_wh2(mos, origin):
    """Internal transfer WH-1 -> WH-2 for everything the MOs still lack at WH-2 (done by the WH-1 stores in-charge)."""
    w1, w2 = wh('WH1'), wh('WH2')
    need = {}
    for mo in mos:
        for mv in mo.move_raw_ids:
            need[mv.product_id] = need.get(mv.product_id, 0) + mv.product_uom_qty
    items = []
    for p, q in need.items():
        have = p.with_context(location=w2.lot_stock_id.id).qty_available
        short = q - max(have, 0)
        if short > 0:
            items.append((p, int(round(short))))
    if not items:
        return env['stock.picking']
    anil = user('anil.kumar')
    pk = env['stock.picking'].with_user(anil).create({
        'picking_type_id': w1.int_type_id.id, 'location_id': w1.lot_stock_id.id, 'location_dest_id': w2.lot_stock_id.id,
        'origin': origin, 'move_ids': [Command.create({
            'name': p.display_name, 'product_id': p.id, 'product_uom_qty': q, 'product_uom': p.uom_id.id,
            'location_id': w1.lot_stock_id.id, 'location_dest_id': w2.lot_stock_id.id}) for p, q in items]})
    pk.action_confirm()
    pk.action_assign()
    short = pk.move_ids.filtered(lambda m: m.state != 'assigned')
    assert not short, 'WH-1 lacks stock for: %s' % short.mapped('product_id.display_name')
    pk.move_line_ids.write({'picked': True})
    res = pk.button_validate()
    assert pk.state == 'done', (pk.state, res)
    return pk

def new_mo(product, qty, origin, user_rec, bom=None):
    w2 = wh('WH2')
    vals = {'product_id': product.id, 'product_qty': qty, 'origin': origin, 'picking_type_id': w2.manu_type_id.id,
            'product_uom_id': product.uom_id.id}
    if bom:
        vals['bom_id'] = bom.id
    mo = env['mrp.production'].with_user(user_rec).create(vals)
    mo.location_dest_id = wloc('WH2', 'Finished Goods') if product.accel_category == 'drone' else w2.lot_stock_id
    mo.action_confirm()
    return mo

def produce(mo, lot_name, operator, day, qc_user=None, qc_fail_title=None):
    """Run all work orders (with time logs), pass quality checks, consume serials and finish the MO."""
    p = mo.product_id
    lot = env['stock.lot'].create({'name': lot_name, 'product_id': p.id, 'company_id': env.company.id})
    mo.action_assign()
    mo.lot_producing_id = lot
    mo.qty_producing = mo.product_qty
    for i, wo in enumerate(mo.workorder_ids.sorted('id')):
        w = wo.with_user(operator)
        w.button_start()
        for chk in wo.sudo().check_ids.filtered(lambda c: c.quality_state == 'none'):
            chk.with_user(qc_user or operator).do_pass()
        w.button_finish()
        start = dt(day + i // 3, 9 + (i % 3) * 3)
        wo.sudo().time_ids.write({'date_start': start, 'date_end': start + _dt.timedelta(minutes=wo.duration_expected or 60),
                                  'user_id': operator.id})
    mo.move_raw_ids.write({'picked': True})
    mo.move_raw_ids.move_line_ids.write({'picked': True})
    mo.with_user(user('vikram.singh')).with_context(skip_consumption=True, skip_immediate=True, skip_backorder=True).button_mark_done()
    assert mo.state == 'done', (mo.name, mo.state)
    return lot
