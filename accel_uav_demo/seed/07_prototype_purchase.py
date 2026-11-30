# Story step 2: prototype purchase – RFQ to 4 vendors, compare, pick best price, approval, receipt in WH-1, QC, bill
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
rnd_acc = ace.accel_rnd_account_id
suresh, rajesh, anil, sunita = user('suresh.reddy'), user('rajesh.menon'), user('anil.kumar'), user('sunita.sharma')
V = lambda n: env['res.partner'].search([('name', 'like', n)], limit=1)
vend = {'V2': V('Rotorix'), 'V3': V('AvionCore'), 'V7': V('Shenzhen'), 'V8': V('Hamburg')}
PT = lambda c: env['product.template'].search([('default_code', '=', c)], limit=1)
# make sure all 4 vendors quote all 3 prototype items
usd, eur, inr = env.ref('base.USD'), env.ref('base.EUR'), env.ref('base.INR')
CFG = {'V2': (inr, 1, 1.00, 12, 4), 'V3': (inr, 1, 1.09, 9, 1), 'V7': (usd, 83.5, 0.78, 30, 8), 'V8': (eur, 90.2, 1.35, 20, 2)}
for code in ('MOT-U8', 'ESC-40', 'GPS-RTK'):
    t = PT(code)
    for vk, (cur, fx, mult, lead, moq) in CFG.items():
        if not env['product.supplierinfo'].search_count([('product_tmpl_id', '=', t.id), ('partner_id', '=', vend[vk].id)]):
            env['product.supplierinfo'].create({'partner_id': vend[vk].id, 'product_tmpl_id': t.id, 'min_qty': 1 if vk != 'V7' else moq,
                                                'delay': lead, 'price': round(t.standard_price * mult / fx, 2), 'currency_id': cur.id})
commit()
LINES = [('MOT-U8', 5), ('ESC-40', 4), ('GPS-RTK', 1)]
PO = env['purchase.order']
pos = {}
for vk, partner in vend.items():
    pos[vk] = PO.with_user(suresh).create({
        'partner_id': partner.id, 'origin': 'Prototype P1 – RFQ comparison', 'date_order': days(-62),
        'order_line': [Command.create({'product_id': PT(c).product_variant_id.id, 'product_qty': q,
                                       'analytic_distribution': {str(rnd_acc.id): 100.0}}) for c, q in LINES]})
for vk, po in pos.items():
    po.alternative_po_ids = [Command.set([p.id for k, p in pos.items() if k != vk])]
commit()
def inr_total(po):
    return po.currency_id._convert(po.amount_total, inr, env.company, days(-62))
totals = {k: inr_total(p) for k, p in pos.items()}
best = min(totals, key=totals.get)
print('RFQ totals (INR):', {k: round(v) for k, v in totals.items()}, 'best =', best, pos[best].partner_id.name)
# choose best price: confirm winner, cancel the other quotes
winner = pos[best]
for k, p in pos.items():
    if k != best:
        p.with_user(suresh).button_cancel()
winner.with_user(suresh).button_confirm()
print('winner state after confirm:', winner.state, winner.name)
if winner.state == 'to approve':
    winner.with_user(rajesh).button_approve()
print('winner state after MD approval:', winner.state)
commit()

# Receipt in WH-1 with serial numbers + QC on receipt
def receive(po, user_rec):
    picking = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))[:1]
    picking = picking.with_user(user_rec)
    picking.action_confirm()
    picking.move_ids.move_line_ids.unlink()
    for mv in picking.move_ids:
        p = mv.product_id
        if p.tracking == 'serial':
            for nm in lot_names(p, int(mv.product_uom_qty)):
                env['stock.move.line'].create({'move_id': mv.id, 'picking_id': picking.id, 'product_id': p.id,
                    'location_id': mv.location_id.id, 'location_dest_id': mv.location_dest_id.id,
                    'lot_name': nm, 'quantity': 1, 'product_uom_id': mv.product_uom.id})
        else:
            env['stock.move.line'].create({'move_id': mv.id, 'picking_id': picking.id, 'product_id': p.id,
                'location_id': mv.location_id.id, 'location_dest_id': mv.location_dest_id.id,
                'quantity': mv.product_uom_qty, 'product_uom_id': mv.product_uom.id})
    for chk in picking.sudo().check_ids:
        chk.with_user(sunita).do_pass()
    res = picking.button_validate()
    if isinstance(res, dict):
        wiz = env[res['res_model']].with_context(**res.get('context', {})).create({})
        wiz.process() if hasattr(wiz, 'process') else None
    return picking
pick = receive(winner, anil)
commit()
print('receipt', pick.name, pick.state, 'checks:', len(pick.check_ids))

# Vendor bill (carries the R&D analytic account → feeds R&D spend)
winner.action_create_invoice()
bill = winner.invoice_ids[:1]
bill.write({'invoice_date': days(-55), 'ref': 'INV/%s/2026/0481' % best})
bill.action_post()
commit()
print('STAGE7 OK bill=%s %s total=%s %s' % (bill.name, bill.state, bill.amount_total, bill.currency_id.name))
