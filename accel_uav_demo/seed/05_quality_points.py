# Stage 3c: quality control points (incoming + final QC per operation)
wh1, wh2 = env['stock.warehouse'].search([('code', '=', 'WH1')]), env['stock.warehouse'].search([('code', '=', 'WH2')])
# ---------------- Quality control points ----------------
QP = env['quality.point']
t_pf = env.ref('quality_control.test_type_passfail')
t_meas = env.ref('quality_control.test_type_measure')
qteam = env['quality.alert.team'].search([], limit=1)
serial_comps = env['product.template'].search([('accel_serial_policy', '=', 'serial'), ('accel_category', 'not in', ('drone', 'subsystem'))])
if not QP.search_count([('title', '=', 'Incoming inspection – serial & visual check')]):
    QP.create({'title': 'Incoming inspection – serial & visual check', 'product_ids': [Command.set(serial_comps.product_variant_ids.ids)],
               'picking_type_ids': [Command.set(wh1.in_type_id.ids)], 'test_type_id': t_pf.id, 'team_id': qteam.id,
               'note': '<p>Verify serial label matches packing list, no physical damage, connectors intact.</p>',
               'failure_message': '<p>Quarantine the item and raise a Failure Disposition.</p>'})
    QP.create({'title': 'Incoming battery voltage check (12S pack ≈ 44.4 V)', 'product_ids': [Command.set(
                   env['product.product'].search([('default_code', 'in', ('BAT-16', 'BAT-22'))]).ids)],
               'picking_type_ids': [Command.set(wh1.in_type_id.ids)], 'test_type_id': t_meas.id, 'team_id': qteam.id,
               'norm': 44.4, 'tolerance_min': 43.5, 'tolerance_max': 45.5})
mo_type = wh2.manufacturing_type_id if 'manufacturing_type_id' in wh2._fields else wh2.manu_type_id
for tmpl in env['product.template'].search([('default_code', 'in', ('DRN-ACE', 'DRN-VNK'))]):
    bom = env['mrp.bom'].search([('product_tmpl_id', '=', tmpl.id)], limit=1)
    opn = bom.operation_ids.filtered(lambda o: o.name == 'Final QC checklist')
    if QP.search_count([('product_ids', 'in', tmpl.product_variant_ids.ids), ('operation_id', '=', opn.id)]):
        continue
    for title in ('Motor spin & vibration test', 'GNSS lock & compass calibration check', 'Payload / gimbal stability check',
                  'Failsafe & return-to-home test', 'Pre-handover visual & labelling check'):
        QP.create({'title': title, 'product_ids': [Command.set(tmpl.product_variant_ids.ids)],
                   'picking_type_ids': [Command.set(mo_type.ids)], 'operation_id': opn.id, 'test_type_id': t_pf.id,
                   'team_id': qteam.id, 'measure_on': 'product'})
commit()
print('STAGE3c OK qpoints=%s' % QP.search_count([]))
