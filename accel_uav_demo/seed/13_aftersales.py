# Story step 8: AMC contract (1-month and 6-month triggers), faulty gimbal ticket -> field engineer -> repair linked to serial,
#               recurring failure flagged to R&D
mohan, imran, meera = user('mohan.das'), user('imran.sheikh'), user('meera.iyer')
tender = env['accel.tender'].search([('tender_number', '=', 'TSRSC/UAV/2026/114')])
cust = tender.partner_id
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
PS = lambda c: env['product.template'].search([('default_code', '=', c)], limit=1)
lots = lambda code, names: [env['stock.lot'].search([('name', '=', n)], limit=1) for n in names]
l2, l3 = env['stock.lot'].search([('name', '=', 'DRN-ACE-26-0002')]), env['stock.lot'].search([('name', '=', 'DRN-ACE-26-0003')])
gim_mod = env['stock.lot'].search([('name', 'like', 'SUB-GIM-26-')], order='id desc')
gcs_lot = env['stock.lot'].search([('name', '=', 'SUB-GCS-26-0001')])

# ---- checklists (pre-use checklist given to the customer)
CL = {
 'ACE-V': ['Battery voltage per cell within 4.15–4.20 V / pack balanced', 'Propellers & lift motors: no cracks, free spin',
           'Airframe, wing joints and payload latch secure', 'GNSS lock ≥ 14 satellites & compass calibrated',
           'Datalink range check at 100 m', 'Gimbal self-test passed, no drift', 'Failsafe / return-to-home test on the ground',
           'Firmware & mission software version noted'],
 'Vinashak': ['Battery pack inspection', 'Motors & propellers', 'Seeker lens clean, boresight check', 'Launcher / hand-launch drill'],
 'Gimbal': ['Gimbal motors free movement', 'Dampers condition', 'Horizon levelling test', 'Camera focus & cable check'],
}
cls = {k: env['accel.amc.checklist'].search([('name', 'like', k)], limit=1) for k in CL}
if not cls['Gimbal']:
    cls['Gimbal'] = env['accel.amc.checklist'].search([('name', 'like', 'Gimbal')], limit=1)
for k, items in CL.items():
    c = cls[k]
    if not c.item_ids:
        c.write({'item_ids': [Command.create({'sequence': 10 * (i + 1), 'name': t, 'expected': 'OK / Not OK'}) for i, t in enumerate(items)]})
cls['ACE-V'].product_id = ace
cls['Gimbal'].product_id = PS('SUB-GIM')

# ---- AMC fee as a subscription (recurring sale order)
plan = env['sale.subscription.plan'].search([('billing_period_unit', '=', 'year')], limit=1)
amc_so = env['sale.order'].with_user(mohan).create({
    'partner_id': cust.id, 'plan_id': plan.id, 'origin': tender.name + ' – AMC', 'client_order_ref': 'AMC-TSRSC-2026',
    'order_line': [Command.create({'product_id': PS('AMC-ACE').product_variant_id.id, 'product_uom_qty': 2}),
                   Command.create({'product_id': PS('AMC-GIM').product_variant_id.id, 'product_uom_qty': 2})]})
amc_so = env['sale.order'].browse(amc_so.id)
amc_so.action_confirm()
print('AMC subscription', amc_so.name, amc_so.state, amc_so.amount_total)

# ---- AMC contract with per-product triggers -> generates field-service visits
amc = env['accel.amc.contract'].with_user(mohan).create({
    'partner_id': cust.id, 'start_date': days(-3), 'term_months': 12, 'technician_id': imran.id, 'sale_order_id': amc_so.id,
    'line_ids': [Command.create({'product_id': ace.product_variant_id.id if False else l2.product_id.id, 'lot_id': l2.id, 'trigger_months': '6', 'checklist_id': cls['ACE-V'].id}),
                 Command.create({'product_id': l3.product_id.id, 'lot_id': l3.id, 'trigger_months': '6', 'checklist_id': cls['ACE-V'].id}),
                 Command.create({'product_id': gim_mod[0].product_id.id, 'lot_id': gim_mod[0].id, 'trigger_months': '1', 'checklist_id': cls['Gimbal'].id}),
                 Command.create({'product_id': gcs_lot.product_id.id, 'lot_id': gcs_lot.id, 'trigger_months': '12', 'checklist_id': cls['ACE-V'].id})]})
amc = env['accel.amc.contract'].browse(amc.id)
amc.action_start()
print('AMC', amc.name, amc.state, 'visits:', len(amc.task_ids), sorted(set(amc.task_ids.mapped('accel_visit_month'))))
commit()

# ---- warranty tickets tied to the unit serial
team = env['helpdesk.team'].search([('company_id', '=', env.company.id)], limit=1)
team.write({'name': 'After-sales Support', 'use_fsm': True})
fsm_proj = team.fsm_project_id
gim_comp = PS('GIM-3A').product_variant_id
def gim_serial_in(unit):
    w = env['accel.trace.wizard'].create({'lot_id': unit.id, 'mode': 'forward'})
    w.action_trace()
    return w.line_ids.filtered(lambda l: l.product_id == gim_comp).lot_id[:1], w
g2, tw = gim_serial_in(l2)
print('traceability of', l2.name, '->', [(l.indent + l.product_id.default_code, l.lot_id.name, l.vendor_id.name, l.purchase_id.name) for l in tw.line_ids][:6])
g3, _ = gim_serial_in(l3)
TK = env['helpdesk.ticket']
t1 = TK.with_user(mohan).create({
    'name': 'Gimbal drifting and jittering during survey flight', 'partner_id': cust.id, 'team_id': team.id,
    'product_id': l2.product_id.id, 'lot_id': l2.id, 'accel_failed_component_id': gim_comp.id, 'accel_failed_lot_id': g2.id,
    'description': 'Customer reports gimbal horizon drift after 20 min of flight on unit %s.' % l2.name, 'priority': '2'})
t1 = TK.browse(t1.id)
task = env['project.task'].create({
    'name': 'Repair gimbal – ' + l2.name, 'project_id': fsm_proj.id, 'is_fsm': True, 'partner_id': cust.id,
    'helpdesk_ticket_id': t1.id, 'user_ids': [Command.set([imran.id])], 'accel_lot_id': l2.id, 'accel_failed_component_id': gim_comp.id,
    'planned_date_begin': dt(-1, 5), 'date_deadline': dt(-1, 12), 'allocated_hours': 4,
    'accel_repair_notes': 'Gimbal damper replaced and horizon re-calibrated on site. Serial of replaced gimbal: %s.' % g2.name})
env['account.analytic.line'].create({'name': 'On-site repair', 'task_id': task.id, 'project_id': fsm_proj.id,
                                     'employee_id': env['hr.employee'].search([('user_id', '=', imran.id)], limit=1).id,
                                     'unit_amount': 3.5, 'date': days(-1)})
done_stage = env['project.task.type'].search([('name', 'ilike', 'done')], limit=1)
task.write({'state': '1_done'})
t1.write({'stage_id': env['helpdesk.stage'].search([('team_ids', 'in', team.id), ('fold', '=', True)], limit=1).id})
print('ticket1', t1.name, t1.stage_id.name, 'recurring?', t1.accel_is_recurring, t1.accel_recurrence_count)
# second ticket on the other unit with the SAME failing component -> recurrence is flagged and sent to R&D
t2 = TK.with_user(mohan).create({
    'name': 'Gimbal not stabilising – second unit', 'partner_id': cust.id, 'team_id': team.id,
    'product_id': l3.product_id.id, 'lot_id': l3.id, 'accel_failed_component_id': gim_comp.id, 'accel_failed_lot_id': g3.id,
    'description': 'Same symptom as the earlier ticket on %s.' % l2.name, 'priority': '3'})
t2 = TK.browse(t2.id)
print('ticket2', t2.name, 'recurring?', t2.accel_is_recurring, t2.accel_recurrence_count, 'CA:', t2.accel_ca_id.reference)
ca = t2.accel_ca_id
ca.write({'responsible_id': meera.id})
ca.action_analysis()
commit()
print('STAGE13 OK')
