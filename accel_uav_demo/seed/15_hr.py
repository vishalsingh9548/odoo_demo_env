# Story step 10: HR – contracts, biometric-style attendance, time off, payroll run, recruitment pipeline, expense
import random
random.seed(11)
anjali = user('anjali.desai')
admin_emp = env['hr.employee'].search([('name', '=', 'Administrator')])
admin_emp.write({'active': False}) if admin_emp else None
emps = env['hr.employee'].search([])
print('headcount', len(emps))

def step(name, fn):
    try:
        fn(); commit(); print('OK  ', name)
    except Exception as e:
        env.cr.rollback(); print('FAIL', name, type(e).__name__, str(e)[:300])

# Postgres here does not know the alias "Asia/Calcutta" -> use the canonical India zone name everywhere
env['resource.calendar'].search([]).write({'tz': 'Asia/Kolkata'})
env['resource.resource'].search([]).write({'tz': 'Asia/Kolkata'})
env['res.users'].search([]).write({'tz': 'Asia/Kolkata'})
commit()

# ---- contracts (needed for payroll)
def contracts():
    Contract = env['hr.contract']
    for e in emps:
        if Contract.search_count([('employee_id', '=', e.id)]):
            continue
        base = 90000 if 'Director' in (e.job_title or '') else 70000 if 'Manager' in (e.job_title or '') or 'Head' in (e.job_title or '') else \
            52000 if 'Engineer' in (e.job_title or '') else 28000
        Contract.create({'name': 'Contract – %s' % e.name, 'employee_id': e.id, 'wage': base + random.choice((0, 2000, 4000, 6000)),
                         'date_start': days(-420), 'state': 'open', 'department_id': e.department_id.id, 'job_id': e.job_id.id})
step('contracts', contracts)

# ---- attendance from the "biometric device" (technical mode) for the last 22 working days
def attendance():
    A = env['hr.attendance']
    vals = []
    for e in emps:
        for back in range(1, 32):
            d = days(-back)
            if d.weekday() >= 6 or (d.weekday() == 5 and back % 2):      # Sundays off, alternate Saturdays off
                continue
            if random.random() < 0.05:
                continue                                                   # absent / leave
            cin = _dt.datetime.combine(d, _dt.time(3, 30)) + _dt.timedelta(minutes=random.randint(-20, 35))   # UTC → ~09:00 IST
            cout = cin + _dt.timedelta(hours=9, minutes=random.randint(-30, 70))
            vals.append({'employee_id': e.id, 'check_in': cin, 'check_out': cout, 'in_mode': 'technical', 'out_mode': 'technical'})
    A.create(vals)
    print('attendance rows', len(vals))
step('attendance (biometric)', attendance)

# ---- time off
def leaves():
    if env['hr.leave'].search_count([]):
        return
    lt = env['hr.leave.type'].search([('requires_allocation', '=', 'no')], limit=2)
    people = env['hr.employee'].search([('department_id.name', 'in', ('Production', 'Field Technicians'))], limit=4)
    for i, e in enumerate(people):
        l = env['hr.leave'].with_context(leave_skip_state_check=True).create({
            'employee_id': e.id, 'holiday_status_id': lt[0].id, 'request_date_from': days(5 + i), 'request_date_to': days(6 + i),
            'name': 'Family function'})
        if i < 2:
            l.sudo().action_validate()
step('time off', leaves)

# ---- payroll run for the previous month
def payroll():
    first = _dt.date(TODAY.year, TODAY.month, 1)
    pm_end = first - _dt.timedelta(days=1)
    pm_start = pm_end.replace(day=1)
    sal = env['account.journal'].search([('name', '=', 'Salaries'), ('company_id', '=', env.company.id)], limit=1)
    if not sal.default_account_id:
        sal.default_account_id = env['account.account'].search([('account_type', '=', 'expense'), ('name', 'ilike', 'salar')], limit=1) or \
            env['account.account'].search([('account_type', '=', 'expense')], limit=1)
    run = env['hr.payslip.run'].create({'name': 'Salaries %s' % pm_start.strftime('%B %Y'), 'date_start': pm_start, 'date_end': pm_end})
    wiz = env['hr.payslip.employees'].with_context(active_id=run.id).create({'employee_ids': [Command.set(emps.ids)]})
    wiz.compute_sheet()
    run.slip_ids.compute_sheet()
    print('payslips', len(run.slip_ids), [(s.employee_id.name, round(s.net_wage)) for s in run.slip_ids[:3]])
    run.action_validate()
    print('run state', run.state)
step('payroll run', payroll)

# ---- recruitment pipeline for "Flight Test Engineer"
def recruitment():
    job = env['hr.job'].search([('name', '=', 'Flight Test Engineer')], limit=1) or env['hr.job'].create({
        'name': 'Flight Test Engineer', 'department_id': env['hr.department'].search([('name', '=', 'Flight Test')], limit=1).id,
        'no_of_recruitment': 2, 'description': 'Plan and fly validation tests, record parameters, own test reports.'})
    stages = env['hr.recruitment.stage'].search([], order='sequence')
    cands = [('Aarav Mehta', 'Remote pilot, 4 yrs UAV test'), ('Ishita Banerjee', 'Avionics test engineer'),
             ('Kunal Saxena', 'Ex-defence flight technician'), ('Meghna Rao', 'Systems engineer, GIS payloads'),
             ('Sameer Qureshi', 'Remote pilot (DGCA licensed)'), ('Tanvi Kulkarni', 'Test engineer, aerospace'),
             ('Yogesh Patil', 'UAV integration engineer')]
    for i, (n, note) in enumerate(cands):
        cd = env['hr.candidate'].create({'partner_name': n, 'email_from': n.lower().replace(' ', '.') + '@mail.example'})
        env['hr.applicant'].create({'candidate_id': cd.id, 'job_id': job.id, 'stage_id': stages[min(i % len(stages), len(stages) - 1)].id})
    print('applicants', env['hr.applicant'].search_count([('job_id', '=', job.id)]))
step('recruitment', recruitment)

# ---- one expense report (field engineer)
def expense():
    imran = env['hr.employee'].search([('work_email', '=', 'imran.sheikh@accel-demo.com')], limit=1)
    prod = env['product.product'].search([('can_be_expensed', '=', True)], limit=1)
    ex = env['hr.expense'].create({'name': 'Travel & lodging – AMC visit', 'employee_id': imran.id, 'product_id': prod.id,
                                   'total_amount_currency': 4200, 'date': days(-2)})
    ex.sudo().action_submit_expenses() if hasattr(ex, 'action_submit_expenses') else None
step('expense', expense)
print('STAGE15 done')
