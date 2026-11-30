# Story steps 1-2 (part): CRM tender lead -> tender -> quotation; R&D project, prototype costing, timesheets
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
trial_var = variant(ace, 'PL-02 Mapping RGB', 'Standard 16 Ah')
cust = env['res.partner'].search([('name', 'like', 'Telangana State Remote Sensing')], limit=1)
priya, meera, arjun, karan = user('priya.nair'), user('meera.iyer'), user('arjun.varma'), user('karan.malhotra')

# 1. CRM opportunity -> tender -> quotation for ONE trial unit
stage = env['crm.stage'].search([], limit=1)
lead = env['crm.lead'].with_user(priya).create({
    'name': 'TSRSC – Aerial Mapping Drone Tender (ACE-V)', 'type': 'opportunity', 'partner_id': cust.id,
    'expected_revenue': 4800000, 'user_id': priya.id, 'description': 'State government tender for hybrid VTOL mapping drones. Trial unit mandatory before order.'})
tender = env['accel.tender'].with_user(priya).create({
    'tender_number': 'TSRSC/UAV/2026/114', 'title': 'Supply of Hybrid VTOL Mapping Drones with GCS (2 nos.)',
    'partner_id': cust.id, 'lead_id': lead.id, 'user_id': priya.id, 'estimated_value': 4800000, 'emd_amount': 96000,
    'emd_status': 'paid', 'publish_date': days(-80), 'submission_date': days(-72), 'trial_date': days(-18),
    'product_id': trial_var.id, 'tender_qty': 1.0})
tender.action_submit_bid()
tender.action_create_quotation()
quote = tender.sale_order_id
quote.write({'validity_date': days(30)})
quote.message_post(body='Quotation for ONE trial unit as required by the tender conditions.')
commit()

# other tenders so the tracker looks alive (different statuses)
T = env['accel.tender']
for num, title, dept, st, val, emd, emd_st, res in (
    ('MLRD/GIS/2026/033', 'Drone survey of 400 villages (DaaS)', 'Maharashtra Land Records', 'bid', 3600000, 72000, 'paid', 'pending'),
    ('NHSD/ISR/2026/008', 'Corridor monitoring drones – 4 nos.', 'National Highways Survey', 'draft', 9200000, 184000, 'not_paid', 'pending'),
    ('APFMA/MAP/2026/021', 'Forest mapping – LiDAR payload drone', 'Andhra Pradesh Forest Mapping', 'lost', 5100000, 102000, 'refunded', 'failed'),
    ('WCTC/INT/2026/005', 'Interceptor drone trial – Western Command', 'Western Command Trials Cell', 'trial', 7600000, 152000, 'paid', 'pending')):
    p = env['res.partner'].search([('name', 'like', dept)], limit=1)
    rec = T.with_user(priya).create({'tender_number': num, 'title': title, 'partner_id': p.id, 'user_id': priya.id,
                                     'estimated_value': val, 'emd_amount': emd, 'emd_status': emd_st,
                                     'publish_date': days(-60), 'submission_date': days(-45), 'trial_result': res,
                                     'product_id': (ace if 'ACE' in title else ace).product_variant_id.id, 'tender_qty': 2})
    rec.write({'state': st, 'loss_reason': 'L2 on price – technical score lower' if st == 'lost' else False})
commit()

# 2. R&D project + prototype costing + engineering timesheets
rnd_acc = ace.accel_rnd_account_id
proj = env['project.project'].with_user(meera).create({
    'name': 'ACE-V Prototype – R&D Project', 'allow_timesheets': True, 'account_id': rnd_acc.id,
    'partner_id': cust.id, 'user_id': meera.id, 'description': 'Prototype build, design changes (motor swap), flight validation.'})
tasks = {}
for nm in ('Concept & airframe design', 'Propulsion selection & motor change', 'Avionics integration', 'Payload integration',
           'Flight test & tuning', 'Certification documentation'):
    tasks[nm] = env['project.task'].create({'name': nm, 'project_id': proj.id, 'user_ids': [Command.set([arjun.id])],
                                            'allocated_hours': 80})
proto = env['accel.prototype'].with_user(meera).create({
    'name': 'ACE-V Hybrid VTOL – Prototype P1 (trial unit)', 'product_tmpl_id': ace.id, 'project_id': proj.id,
    'bom_id': env['mrp.bom'].search([('product_tmpl_id', '=', ace.id)], limit=1).id, 'budget': 1200000, 'state': 'build'})
emp = lambda login: env['hr.employee'].search([('user_id', '=', user(login).id)], limit=1)
TS = env['account.analytic.line']
logs = [('arjun.varma', 'Concept & airframe design', 36, -70), ('arjun.varma', 'Propulsion selection & motor change', 28, -52),
        ('meera.iyer', 'Concept & airframe design', 14, -68), ('meera.iyer', 'Propulsion selection & motor change', 10, -50),
        ('arjun.varma', 'Avionics integration', 32, -45), ('karan.malhotra', 'Flight test & tuning', 24, -22),
        ('arjun.varma', 'Payload integration', 26, -38), ('meera.iyer', 'Certification documentation', 12, -15)]
for login, task, hrs, d in logs:
    TS.create({'name': task, 'project_id': proj.id, 'task_id': tasks[task].id, 'employee_id': emp(login).id,
               'unit_amount': hrs, 'date': days(d), 'account_id': rnd_acc.id})
commit()
print('STAGE6 OK tender=%s quote=%s project=%s rnd_cost=%.0f' % (tender.name, quote.name, proj.name, proto.total_cost))
