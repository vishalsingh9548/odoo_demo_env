# Story step 7: trial delivered -> trial passed -> order confirmed (bigger qty) -> production -> delivery with serials -> GST invoice -> payment
w2 = wh('WH2')
kavitha, priya, vikram, ramesh, deepak, sunita = user('kavitha.rao'), user('priya.nair'), user('vikram.singh'), user('ramesh.yadav'), user('deepak.joshi'), user('sunita.sharma')
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
tender = env['accel.tender'].search([('tender_number', '=', 'TSRSC/UAV/2026/114')])
cust, lead = tender.partner_id, tender.lead_id
var = tender.product_id
unit1 = tender.trial_lot_id

# 1. trial unit handed over for the government trial
dl = env['stock.picking'].search([('origin', '=', tender.name + ' – trial unit'), ('state', '!=', 'cancel')], limit=1)
res = dl.with_user(kavitha).button_validate()
print('trial delivery', dl.name, dl.state)
tender.write({'trial_result': 'passed', 'trial_date': days(-18), 'state': 'trial',
              'trial_notes': 'Trial passed at TSRSC test range: 3 sorties, mapping accuracy within spec. Committee recommends procurement of 2 units + 2 GCS.'})

# 2. order confirmation after the trial
PS = lambda c: env['product.template'].search([('default_code', '=', c)], limit=1)
gcs = PS('SUB-GCS').product_variant_id
train = PS('TRN-DOCUS').product_variant_id
so = env['sale.order'].with_user(priya).create({
    'partner_id': cust.id, 'warehouse_id': w2.id, 'client_order_ref': tender.tender_number + ' / WO-2026-07', 'origin': tender.name,
    'opportunity_id': lead.id, 'date_order': dt(-9), 'user_id': priya.id,
    'order_line': [Command.create({'product_id': var.id, 'product_uom_qty': 2}),
                   Command.create({'product_id': gcs.id, 'product_uom_qty': 2}),
                   Command.create({'product_id': train.id, 'product_uom_qty': 4})]})
so = env['sale.order'].browse(so.id)   # back to superuser env
so.action_confirm()
tender.sale_order_id.action_cancel() if tender.sale_order_id.state in ('draft', 'sent') else None
tender.write({'sale_order_id': so.id})
tender.action_won()
lead.action_set_won()
print('SO', so.name, so.state, so.amount_total, 'tax lines:', so.order_line[0].tax_id.mapped('name'), 'fiscal', so.fiscal_position_id.name)
commit()

# 3. production of the order: 2 drones (each with its own FC kit + gimbal module) and 2 GCS
fck = PS('SUB-FCK').product_variant_id
gim = PS('SUB-GIM').product_variant_id
subs = []
for i in range(2):
    subs += [new_mo(fck, 1, so.name + ' / FC Kit', vikram), new_mo(gim, 1, so.name + ' / Gimbal Module', vikram),
             new_mo(gcs, 1, so.name + ' / GCS', vikram)]
supply_wh2(env['mrp.production'].concat(*subs), 'Components for sub-assemblies of ' + so.name)
for n, mo in enumerate(subs):
    produce(mo, lot_names(mo.product_id, 1)[0], ramesh, -8 + n // 3)
mains = [new_mo(var, 1, so.name, vikram) for _ in range(2)]
for m in mains:
    m.procurement_group_id = so.procurement_group_id
supply_wh2(env['mrp.production'].concat(*mains), 'Components for drones of ' + so.name)
for n, (mo, nm) in enumerate(zip(mains, ('DRN-ACE-26-0002', 'DRN-ACE-26-0003'))):
    produce(mo, nm, ramesh, -6 + n * 2)
commit()
print('MOs done:', [(m.name, m.state, m.lot_producing_id.name) for m in mains])

print('STAGE11a OK')
