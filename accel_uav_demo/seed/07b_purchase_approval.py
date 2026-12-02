# Purchase above Rs 1,00,000 needs Management approval + one PO left "waiting approval" for the live demo
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
rnd_acc = ace.accel_rnd_account_id
suresh, rajesh, anil, sunita = user('suresh.reddy'), user('rajesh.menon'), user('anil.kumar'), user('sunita.sharma')
V = lambda n: env['res.partner'].search([('name', 'like', n)], limit=1)
PT = lambda c: env['product.template'].search([('default_code', '=', c)], limit=1)
# Odoo auto-approves orders made by Purchase Managers; the buyer is a Purchase User so > Rs 1 L goes to the MD
suresh.write({'groups_id': [Command.unlink(env.ref('purchase.group_purchase_manager').id),
                            Command.link(env.ref('purchase.group_purchase_user').id)]})
def mkpo(vendor, lines, d, analytic=True):
    return env['purchase.order'].with_user(suresh).create({
        'partner_id': vendor.id, 'date_order': d, 'origin': 'Prototype P1',
        'order_line': [Command.create({'product_id': PT(c).product_variant_id.id, 'product_qty': q,
                                       **({'analytic_distribution': {str(rnd_acc.id): 100.0}} if analytic else {})}) for c, q in lines]})
def receive_bill(po, ref, d):
    pick = po.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel'))[:1].with_user(anil)
    pick.action_confirm()
    pick.move_ids.move_line_ids.unlink()
    for mv in pick.move_ids:
        p = mv.product_id
        if p.tracking == 'serial':
            for nm in lot_names(p, int(mv.product_uom_qty)):
                env['stock.move.line'].create({'move_id': mv.id, 'picking_id': pick.id, 'product_id': p.id,
                    'location_id': mv.location_id.id, 'location_dest_id': mv.location_dest_id.id, 'lot_name': nm, 'quantity': 1,
                    'product_uom_id': mv.product_uom.id})
        else:
            env['stock.move.line'].create({'move_id': mv.id, 'picking_id': pick.id, 'product_id': p.id,
                'location_id': mv.location_id.id, 'location_dest_id': mv.location_dest_id.id, 'quantity': mv.product_uom_qty,
                'product_uom_id': mv.product_uom.id})
    for chk in pick.sudo().check_ids:
        chk.with_user(sunita).do_pass()
    pick.button_validate()
    po.action_create_invoice()
    b = po.invoice_ids[:1]
    b.write({'invoice_date': d, 'ref': ref})
    b.action_post()
    print('received', pick.name, pick.state, 'bill', b.name, b.amount_total)
# PO P00005 (LensTek gimbal + sensors) was already confirmed (before the approval fix) -> receive & bill it
po0 = env['purchase.order'].search([('name', '=', 'P00005')])
if po0 and po0.picking_ids.filtered(lambda p: p.state not in ('done', 'cancel')):
    receive_bill(po0, 'LT/2026/2210', days(-52))
# Airframe order above Rs 1 L -> must be approved by the MD
po = mkpo(V('SkyForge'), [('FRM-ACE', 3)], days(-58))
po.with_user(suresh).button_confirm()
print('PO', po.name, po.state, po.amount_total)
assert po.state == 'to approve', 'expected approval step'
po.with_user(rajesh).button_approve()
print('after MD approval', po.state)
receive_bill(po, 'SF/2026/0912', days(-50))
# waiting-for-approval PO (live demo: approve it as Rajesh)
po2 = mkpo(V('VoltEdge'), [('BAT-16', 4)], days(-1), analytic=False)
po2.with_user(suresh).button_confirm()
print('pending', po2.name, po2.state)
commit()
