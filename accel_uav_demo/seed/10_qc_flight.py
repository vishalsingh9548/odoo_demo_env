# Story steps 5-6: pre-handover QC (deliberate FAIL -> REWORK -> re-check PASS), flight tests, certification
w2 = wh('WH2')
sunita, karan, vikram, kavitha, meera = user('sunita.sharma'), user('karan.malhotra'), user('vikram.singh'), user('kavitha.rao'), user('meera.iyer')
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
tender = env['accel.tender'].search([('tender_number', '=', 'TSRSC/UAV/2026/114')])
cust = tender.partner_id
unit = tender.trial_lot_id
var = unit.product_id

# ---- clean-up of a previous aborted run
for old in env['stock.picking'].search([('origin', '=', tender.name + ' – trial unit')]):
    env['accel.qc.disposition'].search([('check_id', 'in', old.check_ids.ids)]).unlink()
    old.check_ids.unlink(); old.action_cancel(); old.unlink()
oldp = env['quality.point'].search([('title', 'like', 'Pre-handover:')])
env['quality.check'].search([('point_id', 'in', oldp.ids)]).unlink(); oldp.unlink()
commit()
# ---- pre-handover QC points on WH-2 deliveries
t_pf = env.ref('quality_control.test_type_passfail')
team = env['quality.alert.team'].search([], limit=1)
for title in ('Pre-handover: gimbal stability check', 'Pre-handover: GNSS lock & compass check',
              'Pre-handover: labelling, accessories & manuals'):
    if not env['quality.point'].search_count([('title', '=', title)]):
        env['quality.point'].create({'title': title, 'product_ids': [Command.set(ace.product_variant_ids.ids)],
                                     'picking_type_ids': [Command.set(w2.out_type_id.ids)], 'test_type_id': t_pf.id,
                                     'team_id': team.id, 'measure_on': 'product',
                                     'note': '<p>Part of the QC checklist before handing the unit to the customer.</p>'})
commit()

# ---- delivery of the trial unit to the customer (defence / government trial)
dl = env['stock.picking'].with_user(kavitha).create({
    'picking_type_id': w2.out_type_id.id, 'partner_id': cust.id, 'origin': tender.name + ' – trial unit',
    'location_id': w2.lot_stock_id.id, 'location_dest_id': env.ref('stock.stock_location_customers').id,
    'move_ids': [Command.create({'name': var.display_name, 'product_id': var.id, 'product_uom_qty': 1,
                                 'product_uom': var.uom_id.id, 'location_id': w2.lot_stock_id.id,
                                 'location_dest_id': env.ref('stock.stock_location_customers').id})]})
dl.action_confirm(); dl.action_assign()
print('delivery', dl.name, dl.state, 'lot', dl.move_line_ids.lot_id.mapped('name'), 'checks', dl.check_ids.mapped('title'))
checks = dl.sudo().check_ids
for chk in checks:
    if 'gimbal' in (chk.title or ''):
        fail_check = chk
    else:
        chk.with_user(sunita).do_pass()
dl.do_unreserve() if False else None
fail_point = fail_check.point_id
fail_check.with_user(sunita).do_fail()
disp = env['accel.qc.disposition'].search([('check_id', '=', fail_check.id)])
print('disposition auto-created:', disp.name, disp.state, disp.lot_id.name, disp.product_id.display_name)
commit()
# QC in-charge decides REWORK
dl.do_unreserve()
disp = disp.with_user(sunita)
disp.write({'decision': 'rework', 'decision_reason': 'Gimbal vibrates above limit in hover; re-balance dampers and recalibrate – '
                                                       'no component damage, so rework (not scrap).',
            'failure_note': 'Gimbal stability: 0.8° jitter vs 0.3° allowed'})
disp.action_confirm_decision()
mo = disp.rework_mo_id
print('rework MO', mo.name, mo.state, 'raw lots', mo.move_raw_ids.move_line_ids.lot_id.mapped('name'))
# rework done on the shop floor (stock neutral: unit consumed and produced back)
mo.with_user(vikram).action_assign()
mo.lot_producing_id = unit
mo.qty_producing = 1
mo.move_raw_ids.write({'picked': True}); mo.move_raw_ids.move_line_ids.write({'picked': True})
mo.with_user(vikram).with_context(skip_consumption=True, skip_immediate=True, skip_backorder=True).button_mark_done()
print('rework MO state', mo.state)
dl.action_assign()
# re-check -> PASS
rechk = env['quality.check'].sudo().create({'point_id': fail_point.id, 'picking_id': dl.id, 'product_id': var.id,
                                            'lot_id': unit.id, 'team_id': team.id, 'measure_on': 'product'})
rechk.with_user(sunita).do_pass()
disp.action_recheck_passed()
commit()
print('disposition state', disp.state, disp.recheck_state, 'unit stock location:', env['stock.quant'].search([('lot_id', '=', unit.id), ('quantity', '>', 0)]).location_id.complete_name)

# ---- Flight / field tests (Excel sheets replaced)
FT = env['accel.flight.test']
LABELS = {'Endurance': 'min', 'Range (link)': 'km', 'Payload carried': 'kg', 'Wind speed': 'km/h', 'Altitude reached': 'm', 'Battery used': '%'}
def fill(t, vals):
    for l in t.line_ids:
        tgt, act = vals[l.name]
        l.write({'target': tgt, 'actual': act})
TARGETS = {'Endurance': 150, 'Range (link)': 25, 'Payload carried': 2.0, 'Wind speed': 25, 'Altitude reached': 1500, 'Battery used': 90}
def vals(**act): return {k: (TARGETS[k], act[k.split()[0].lower()]) for k in TARGETS}
# prototype mule (Rev 1) – FAILED endurance, motor overheating
mule = env['stock.lot'].create({'name': 'DRN-ACE-26-P001', 'product_id': var.id, 'company_id': env.company.id})
ft1 = FT.with_user(karan).create({'test_type': 'endurance', 'product_id': var.id, 'lot_id': mule.id, 'revision': 'Rev 1',
                                  'test_date': days(-60), 'location': 'Madhapur test field, Hyderabad', 'engineer_id': karan.id})
fill(ft1, vals(endurance=118, range=25.6, payload=2.0, wind=14, altitude=1800, battery=96))
ft1.action_start()
ft1.write({'corrective_action': 'Lift motor T-6215 reached 92 °C at 100 min. Replace with U-8 Lite KV135 (lower winding temperature) '
                                'and re-run endurance test. ECO raised.', 'notes': '<p>Battery drained to 4% – flight terminated by failsafe.</p>'})
attach_ids = [attach('FTR1_flight_log.csv', b'time_s,alt_m,motor_temp_c,batt_pct\n0,0,31,100\n3000,1500,71,52\n6000,1480,92,14\n7080,0,88,4\n', 'accel.flight.test', ft1.id).id,
              attach('FTR1_motor_overheat.png', make_png(150, 60, 50), 'accel.flight.test', ft1.id).id]
ft1.write({'attachment_ids': [Command.set(attach_ids)]})
ft1.action_fail()
ca = env['accel.corrective.action'].search([('flight_test_id', '=', ft1.id)])
ft1.action_raise_corrective_action()
ca = env['accel.corrective.action'].search([('flight_test_id', '=', ft1.id)])
eco = env['mrp.eco'].search([('product_tmpl_id', '=', ace.id)], limit=1)
ca.write({'eco_id': eco.id, 'state': 'eco', 'responsible_id': meera.id, 'root_cause': 'Insufficient motor thermal margin at 22 Ah draw.'})
print('FTR1', ft1.name, ft1.state, ft1.result_summary, 'CA', ca.reference)
# retest on Rev 2 trial unit (via the "Create Retest" button logic) -> PASS
ft2 = FT.browse(ft1.action_create_retest()['res_id']).with_user(karan)
ft2.write({'revision': 'Rev 2 (BOM ACE-R2)', 'lot_id': unit.id, 'production_id': tender.trial_production_id.id,
           'test_date': days(-24), 'location': 'Madhapur test field, Hyderabad', 'corrective_action': False, 'notes': '<p>Retest after ECO: motor replaced.</p>'})
fill(ft2, vals(endurance=184, range=27.2, payload=2.0, wind=16, altitude=1850, battery=78))
ft2.action_start()
ft2.write({'attachment_ids': [Command.set([
    attach('FTR2_flight_log.csv', b'time_s,alt_m,motor_temp_c,batt_pct\n0,0,30,100\n5000,1500,64,56\n11040,0,70,22\n', 'accel.flight.test', ft2.id).id,
    attach('FTR2_field_photo.png', make_png(40, 130, 70), 'accel.flight.test', ft2.id).id,
    attach('FTR2_test_report.pdf', make_pdf('Flight Test Report – Rev 2 retest', ['Unit: ' + unit.name, 'Endurance 184 min (target >= 150)', 'Motor max temp 70 C', 'Result: PASS']), 'accel.flight.test', ft2.id).id])]})
ft2.action_pass()
# facility bench test + field test of the trial unit (acceptance)
for typ, d, loc in (('facility', -27, 'AccelUAV Assembly Lab'), ('acceptance', -19, 'Customer test range (trial)')):
    t = FT.with_user(karan).create({'test_type': typ, 'product_id': var.id, 'lot_id': unit.id, 'revision': 'Rev 2 (BOM ACE-R2)',
                                    'production_id': tender.trial_production_id.id, 'test_date': days(d), 'location': loc, 'engineer_id': karan.id})
    fill(t, vals(endurance=176, range=26.4, payload=2.0, wind=12, altitude=1700, battery=81))
    t.action_start(); t.action_pass()
commit()
print('flight tests', [(f.name, f.state) for f in FT.search([])])

# ---- Certification / test records per product revision
bom2 = env['mrp.bom'].search([('product_tmpl_id', '=', ace.id), ('code', '=', 'ACE-R2')], limit=1)
bom1 = env['mrp.bom'].with_context(active_test=False).search([('product_tmpl_id', '=', ace.id), ('code', '=', 'ACE-R1')], limit=1)
C = env['accel.certification']
def cert(title, ctype, bom, rev, lab, state, issue, valid, retest='none', ca=False, pdf=True, ft=False):
    c = C.with_user(karan).create({'title': title, 'cert_type': ctype, 'product_tmpl_id': ace.id, 'bom_id': bom.id, 'revision': rev,
                                   'lab': lab, 'issue_date': days(issue), 'valid_until': days(valid) if valid else False,
                                   'state': state, 'retest_status': retest, 'corrective_action': ca,
                                   'flight_test_id': ft.id if ft else False})
    if pdf:
        c.attachment_ids = [Command.link(attach('%s.pdf' % c.name.replace('/', '-'), make_pdf(title + ' (demo record)', ['Product: ACE-V', 'Revision: ' + rev, 'Lab: ' + lab, 'Outcome: ' + state]), 'accel.certification', c.id).id)]
    return c
c1 = cert('EMI/EMC compatibility test', 'emi', bom1, 'R1', 'Aerotest Labs (Demo)', 'failed', -58, False, 'required',
          'Radiated emission above limit near the datalink band – add ferrite on harness; retest.')
c1b = cert('EMI/EMC compatibility test – retest', 'emi', bom2, 'R2-RT', 'Aerotest Labs (Demo)', 'passed', -20, 700, 'done')
c1b.retest_of_id = c1; c1.retest_status = 'done'
cert('Environmental test (IP54, -10 to +50 °C, vibration)', 'environmental', bom2, 'R2', 'Aerotest Labs (Demo)', 'passed', -21, 700)
cert('Battery pack safety test', 'battery', bom2, 'R2', 'VoltEdge test house (Demo)', 'passed', -25, 600)
cert('Endurance & flight safety validation', 'airworthiness', bom2, 'R2', 'In-house flight test', 'passed', -24, 365, ft=ft2)
cert('Customer acceptance trial – TSRSC', 'customer', bom2, 'R2', 'TSRSC trial range', 'in_test', -10, 0, pdf=False)
commit()
print('STAGE10 OK certs=%s' % C.search_count([]))
