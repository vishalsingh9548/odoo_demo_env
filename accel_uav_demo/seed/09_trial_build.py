# Story step 4: manufacturing of the single trial unit (BOM Rev 2): sub-assemblies, WH1->WH2 transfer, work orders, serials
w1, w2 = wh('WH1'), wh('WH2')
vikram, ramesh, sunita = user('vikram.singh'), user('ramesh.yadav'), user('sunita.sharma')
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
tender = env['accel.tender'].search([('tender_number', '=', 'TSRSC/UAV/2026/114')])
tender.write({'mfg_warehouse_id': w2.id})
fck = env['product.template'].search([('default_code', '=', 'SUB-FCK')]).product_variant_id
gim = env['product.template'].search([('default_code', '=', 'SUB-GIM')]).product_variant_id

# sub-assemblies first (multi-level BOM)
subs = [new_mo(fck, 1, tender.name + ' / FC Kit', vikram), new_mo(gim, 1, tender.name + ' / Gimbal Module', vikram)]
tr = supply_wh2(subs, 'Components for sub-assemblies (trial unit)')
print('transfer', tr.name if tr else None, tr.state if tr else None)
for mo, d in zip(subs, (-36, -35)):
    produce(mo, lot_names(mo.product_id, 1)[0], ramesh, d)
    print('sub MO done', mo.name, mo.lot_producing_id.name)
commit()

# the trial unit itself (single MO, started from the tender)
tender.action_start_trial()
mo = tender.trial_production_id
print('trial MO', mo.name, mo.bom_id.code, 'v', mo.bom_id.version, mo.picking_type_id.name, [wo.name for wo in mo.workorder_ids][:2])
mo = mo.with_user(vikram)
mo.action_confirm()
tr2 = supply_wh2(mo, 'Components for trial unit ' + mo.name)
print('transfer2', tr2.name if tr2 else None)
lot = produce(mo, lot_names(mo.product_id, 1, 'DRN-ACE')[0], ramesh, -33)
tender.trial_lot_id = lot
commit()
print('STAGE9 OK', mo.name, mo.state, lot.name, [(m.product_id.default_code, m.move_line_ids.mapped('lot_id.name')) for m in mo.move_raw_ids if m.product_id.tracking == 'serial'])
