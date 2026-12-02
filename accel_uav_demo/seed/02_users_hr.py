# Stage 2: departments, 12 team roles (15 users), 45 employees, skills, eLearning courses
G = 'accel_uav_demo.group_accel_'
Dept = env['hr.department']
depts = {}
for n in ('Management', 'Sales & Tenders', 'Supply Chain & Stores', 'R&D / Design', 'Production', 'Quality Control',
          'Flight Test', 'Finance & Accounts', 'HR & Admin', 'Service & AMC', 'Field Technicians'):
    depts[n] = one('hr.department', [('name', '=', n)], name=n)

def grp(*x): return [Command.link(env.ref(i).id) for i in x]
USERS = [
 # login, name, job, dept, groups
 ('rajesh.menon', 'Rajesh Menon', 'Managing Director', 'Management',
  [G+'mgmt', 'sales_team.group_sale_manager', 'purchase.group_purchase_manager', 'stock.group_stock_manager',
   'mrp.group_mrp_manager', 'quality.group_quality_manager', 'mrp_plm.group_plm_manager', 'helpdesk.group_helpdesk_manager',
   'account.group_account_manager', 'project.group_project_manager', 'industry_fsm.group_fsm_manager',
   'hr.group_hr_user', 'hr_attendance.group_hr_attendance_manager', 'hr_holidays.group_hr_holidays_user',
   'hr_timesheet.group_timesheet_manager', 'maintenance.group_equipment_manager', 'hr_expense.group_hr_expense_manager',
   'hr_recruitment.group_hr_recruitment_user', 'website_slides.group_website_slides_manager', 'documents.group_documents_manager',
   G+'finance', G+'production', G+'rnd', G+'tender', G+'qc', G+'service', G+'supply', G+'hr', G+'flight']),
 ('priya.nair', 'Priya Nair', 'Sales & Tender Manager', 'Sales & Tenders',
  [G+'tender', 'sales_team.group_sale_manager', 'sign.group_sign_user', 'documents.group_documents_user']),
 ('suresh.reddy', 'Suresh Reddy', 'Supply Chain / Purchase Manager', 'Supply Chain & Stores',
  [G+'supply', 'purchase.group_purchase_user', 'purchase_requisition.group_purchase_alternatives',
   'stock.group_stock_user', 'account.group_account_invoice']),
 ('anil.kumar', 'Anil Kumar', 'Stores In-charge – WH-1', 'Supply Chain & Stores', [G+'store1']),
 ('kavitha.rao', 'Kavitha Rao', 'Stores In-charge – WH-2', 'Supply Chain & Stores', [G+'store2']),
 ('arjun.varma', 'Arjun Varma', 'R&D / Design Engineer', 'R&D / Design',
  [G+'rnd', 'mrp_plm.group_plm_user', 'mrp.group_mrp_user', 'project.group_project_user',
   'hr_timesheet.group_hr_timesheet_user', 'documents.group_documents_user', 'purchase.group_purchase_user']),
 ('meera.iyer', 'Meera Iyer', 'R&D Head', 'R&D / Design',
  [G+'rnd', 'mrp_plm.group_plm_manager', 'mrp.group_mrp_manager', 'project.group_project_manager',
   'hr_timesheet.group_hr_timesheet_user', 'documents.group_documents_user']),
 ('vikram.singh', 'Vikram Singh', 'Production Manager', 'Production',
  [G+'production', 'mrp.group_mrp_manager', 'quality.group_quality_user', 'mrp.group_mrp_routings',
   'maintenance.group_equipment_manager', 'hr_attendance.group_hr_attendance_user'
   if False else 'hr_timesheet.group_hr_timesheet_user']),
 ('ramesh.yadav', 'Ramesh Yadav', 'Shop-floor Operator', 'Production',
  [G+'production', 'mrp.group_mrp_user', 'hr_timesheet.group_hr_timesheet_user']),
 ('sunita.sharma', 'Sunita Sharma', 'QC In-charge', 'Quality Control',
  [G+'qc', 'quality.group_quality_manager', 'mrp.group_mrp_user', 'stock.group_stock_user', 'mrp_plm.group_plm_user']),
 ('karan.malhotra', 'Karan Malhotra', 'Flight Test Engineer', 'Flight Test',
  [G+'flight', 'quality.group_quality_user', 'mrp.group_mrp_user', 'hr_timesheet.group_hr_timesheet_user',
   'documents.group_documents_user']),
 ('deepak.joshi', 'Deepak Joshi', 'Finance / Accounts Manager', 'Finance & Accounts',
  [G+'finance', 'account.group_account_manager', 'hr_expense.group_hr_expense_manager', 'sign.group_sign_user']),
 ('anjali.desai', 'Anjali Desai', 'HR Manager', 'HR & Admin',
  [G+'hr', 'hr.group_hr_manager', 'hr_attendance.group_hr_attendance_manager', 'hr_holidays.group_hr_holidays_manager',
   'hr_payroll.group_hr_payroll_manager', 'hr_recruitment.group_hr_recruitment_manager',
   'hr_appraisal.group_hr_appraisal_manager', 'website_slides.group_website_slides_manager',
   'hr_expense.group_hr_expense_user']),
 ('mohan.das', 'Mohan Das', 'Service / AMC Manager', 'Service & AMC',
  [G+'service', 'helpdesk.group_helpdesk_manager', 'industry_fsm.group_fsm_manager', 'sales_team.group_sale_salesman',
   'project.group_project_user', 'stock.group_stock_user', 'hr_timesheet.group_hr_timesheet_user']),
 ('imran.sheikh', 'Imran Sheikh', 'Field Engineer', 'Field Technicians',
  [G+'field_engineer', 'industry_fsm.group_fsm_user', 'hr_timesheet.group_hr_timesheet_user', 'stock.group_stock_user']),
]
Users = env['res.users'].with_context(no_reset_password=True)
for login, name, job, dept, groups in USERS:
    email = '%s@accel-demo.com' % login
    u = Users.search([('login', '=', email)])
    gids = [Command.link(env.ref(g).id) for g in groups]
    if not u:
        u = Users.create({'name': name, 'login': email, 'email': email, 'password': 'demo123',
                          'groups_id': gids, 'company_ids': [Command.set(env.company.ids)],
                          'company_id': env.company.id})
    else:
        u.write({'groups_id': gids})
    emp = env['hr.employee'].search([('user_id', '=', u.id)], limit=1) or env['hr.employee'].create(
        {'name': name, 'user_id': u.id})
    emp.write({'job_title': job, 'department_id': depts[dept].id, 'work_email': email,
               'hourly_cost': 600 if 'Engineer' in job or 'R&D' in job else 350})
# department managers
for dept, login in (('Management', 'rajesh.menon'), ('R&D / Design', 'meera.iyer'), ('Production', 'vikram.singh'),
                    ('Quality Control', 'sunita.sharma'), ('Finance & Accounts', 'deepak.joshi'),
                    ('HR & Admin', 'anjali.desai'), ('Service & AMC', 'mohan.das'), ('Sales & Tenders', 'priya.nair'),
                    ('Supply Chain & Stores', 'suresh.reddy'), ('Flight Test', 'karan.malhotra')):
    depts[dept].manager_id = env['hr.employee'].search([('work_email', '=', login + '@accel-demo.com')], limit=1)
commit()

# ---- remaining headcount (45 in total) – everybody belongs to a department
EXTRA = [
 ('Harish Babu', 'Mechanical Design Engineer', 'R&D / Design'), ('Lakshmi Prasad', 'Electronics Design Engineer', 'R&D / Design'),
 ('Naveen Chandra', 'Firmware Engineer', 'R&D / Design'), ('Swathi Reddy', 'Systems Engineer', 'R&D / Design'),
 ('Pooja Verma', 'GIS Analyst', 'R&D / Design'), ('Rohit Gupta', 'CAD Engineer', 'R&D / Design'),
 ('Tarun Bhatia', 'Assembly Technician', 'Production'), ('Sandeep Naik', 'Assembly Technician', 'Production'),
 ('Gopal Krishna', 'Wire Harness Technician', 'Production'), ('Bhaskar Rao', 'Wire Harness Technician', 'Production'),
 ('Mahesh Babu', 'Assembly Technician', 'Production'), ('Prakash Jha', 'Production Planner', 'Production'),
 ('Divya Menon', 'QC Inspector', 'Quality Control'), ('Rahul Dravid Nair', 'QC Inspector', 'Quality Control'),
 ('Zoya Khan', 'Incoming Inspection Executive', 'Quality Control'),
 ('Aditya Rao', 'Remote Pilot / Flight Engineer', 'Flight Test'), ('Nikhil Sen', 'Remote Pilot / Flight Engineer', 'Flight Test'),
 ('Shalini Pillai', 'Purchase Executive', 'Supply Chain & Stores'), ('Ganesh Iyer', 'Store Keeper', 'Supply Chain & Stores'),
 ('Ravi Teja', 'Store Keeper', 'Supply Chain & Stores'), ('Fatima Begum', 'Logistics Executive', 'Supply Chain & Stores'),
 ('Manoj Tiwari', 'Field Technician', 'Field Technicians'), ('Srinivas Goud', 'Field Technician', 'Field Technicians'),
 ('Kiran Kumar', 'Field Technician', 'Field Technicians'), ('Abdul Rahman', 'Field Technician', 'Field Technicians'),
 ('Neha Kapoor', 'Business Development Executive', 'Sales & Tenders'), ('Varun Chowdary', 'Tender Executive', 'Sales & Tenders'),
 ('Ritu Agarwal', 'Accounts Executive', 'Finance & Accounts'), ('Sreeja Nambiar', 'HR Executive', 'HR & Admin'),
 ('Joseph Thomas', 'Customer Support Executive', 'Service & AMC'),
]
for name, job, dept in EXTRA:
    one('hr.employee', [('name', '=', name)], name=name, job_title=job, department_id=depts[dept].id,
        hourly_cost=300 if 'Technician' in job or 'Store' in job else 450)
commit()

# ---- Skills & courses (technician training matrix)
st = env['hr.skill.type'].search([('name', '=', 'Drone Technical Skills')], limit=1)
if not st:
    st = env['hr.skill.type'].create({
        'name': 'Drone Technical Skills',
        'skill_level_ids': [Command.create({'name': n, 'level_progress': p}) for n, p in
                            (('Beginner', 25), ('Intermediate', 50), ('Advanced', 75), ('Expert', 100))],
        'skill_ids': [Command.create({'name': n}) for n in
                      ('Wire Harness & Soldering', 'Drone Assembly', 'Gimbal Calibration', 'Flight Controller Tuning',
                       'GPS / RTK Setup', 'LiPo Battery Handling', 'Field Flight Operations', 'QC Inspection')]})
levels = {l.level_progress: l for l in st.skill_level_ids}
skills = {s.name: s for s in st.skill_ids}
required = {'Wire Harness & Soldering': 50, 'Drone Assembly': 75, 'Gimbal Calibration': 75,
            'Flight Controller Tuning': 75, 'GPS / RTK Setup': 50, 'LiPo Battery Handling': 75,
            'Field Flight Operations': 75, 'QC Inspection': 50}
courses = {}
for sname in ('Wire Harness & Soldering', 'Gimbal Calibration', 'LiPo Battery Handling', 'Field Flight Operations'):
    cname = 'Training: ' + sname
    c = env['slide.channel'].search([('name', '=', cname)], limit=1) or env['slide.channel'].create({
        'name': cname, 'channel_type': 'training', 'enroll': 'public', 'is_published': True,
        'description': 'Internal technician course – %s.' % sname,
        'slide_ids': [Command.create({'name': 'Module 1 – Basics', 'slide_category': 'article', 'is_published': True,
                                      'html_content': '<p>Basics of %s as practised at AccelUAV.</p>' % sname}),
                      Command.create({'name': 'Module 2 – Safety & checklist', 'slide_category': 'article',
                                      'is_published': True, 'html_content': '<p>Safety rules and sign-off checklist.</p>'})]})
    courses[sname] = c
for n, s in skills.items():
    s.write({'accel_required_progress': required[n], 'accel_course_id': courses[n].id if n in courses else False})
import random
random.seed(7)
techs = env['hr.employee'].search([('department_id.name', 'in', ('Production', 'Field Technicians', 'Flight Test',
                                                                  'Quality Control'))])
for e in techs:
    pool = random.sample(list(skills), 4)
    for n in pool:
        if not env['hr.employee.skill'].search([('employee_id', '=', e.id), ('skill_id', '=', skills[n].id)]):
            env['hr.employee.skill'].create({'employee_id': e.id, 'skill_id': skills[n].id, 'skill_type_id': st.id,
                                             'skill_level_id': levels[random.choice([25, 50, 50, 75, 100])].id})
# some completed e-learning enrolments
for e in techs[:6]:
    if e.work_contact_id or e.user_id:
        partner = (e.user_id.partner_id or e.work_contact_id)
        ch = list(courses.values())[techs[:6].ids.index(e.id) % 4]
        if partner and not env['slide.channel.partner'].search([('channel_id', '=', ch.id), ('partner_id', '=', partner.id)]):
            env['slide.channel.partner'].create({'channel_id': ch.id, 'partner_id': partner.id})
commit()
print('STAGE2 OK employees=%s users=%s' % (env['hr.employee'].search_count([]), len(USERS)))
