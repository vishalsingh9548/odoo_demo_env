from odoo import api, fields, models, tools, _


class ResPartner(models.Model):
    _inherit = 'res.partner'

    accel_supplier_status = fields.Selection([
        ('new', 'New – not yet evaluated'), ('evaluation', 'Under evaluation'), ('qualified', 'Qualified'),
        ('conditional', 'Conditionally approved'), ('disqualified', 'Disqualified')],
        string='Supplier Qualification', default='new', tracking=False, help='Is this vendor approved to supply us?')
    accel_supplier_rating = fields.Float('Supplier Rating (0-5)', digits=(3, 1), help='Average vendor score out of 5.')
    accel_qualification_ids = fields.One2many('accel.supplier.qualification', 'partner_id', help='Audit history of this vendor.')


class AccelSupplierQualification(models.Model):
    _name = 'accel.supplier.qualification'
    _description = 'Supplier Qualification Record (Custom)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'audit_date desc, id desc'

    name = fields.Char('Reference', default='New', copy=False, readonly=True, help='Auto reference number.')
    partner_id = fields.Many2one('res.partner', 'Vendor', required=True, tracking=True, help='Vendor being audited.')
    audit_date = fields.Date(default=fields.Date.context_today, tracking=True, help='Date of the audit.')
    valid_until = fields.Date(tracking=True, help='Qualification valid until this date.')
    auditor_id = fields.Many2one('res.users', 'Evaluated By', default=lambda s: s.env.user, help='Person who did the evaluation.')
    quality_score = fields.Float('Quality (0-5)', digits=(3, 1), help='Score for quality, 0 to 5.')
    delivery_score = fields.Float('Delivery (0-5)', digits=(3, 1), help='Score for on-time delivery, 0 to 5.')
    price_score = fields.Float('Price (0-5)', digits=(3, 1), help='Score for price, 0 to 5.')
    documentation_score = fields.Float('Documentation / Compliance (0-5)', digits=(3, 1), help='Score for paperwork and compliance, 0 to 5.')
    overall_score = fields.Float('Overall', compute='_compute_overall', store=True, digits=(3, 1), help='Average of the four scores (calculated).')
    state = fields.Selection([('evaluation', 'Under evaluation'), ('qualified', 'Qualified'),
                              ('conditional', 'Conditional'), ('disqualified', 'Disqualified')],
                             default='evaluation', tracking=True, help='Under evaluation, Qualified or Rejected.')
    components = fields.Char('Components supplied', help='Parts this vendor supplies.')
    findings = fields.Text('Audit findings / conditions', help='Audit remarks or conditions.')
    attachment_ids = fields.Many2many('ir.attachment', string='Audit report / Certificates', help='Attach files here (PDFs, photos, reports).')

    @api.depends('quality_score', 'delivery_score', 'price_score', 'documentation_score')
    def _compute_overall(self):
        for rec in self:
            rec.overall_score = (rec.quality_score + rec.delivery_score + rec.price_score + rec.documentation_score) / 4

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('accel.supplier.qualification') or 'New'
        recs = super().create(vals_list)
        recs._sync_partner()
        return recs

    def write(self, vals):
        res = super().write(vals)
        self._sync_partner()
        return res

    def _sync_partner(self):
        for rec in self:
            latest = self.search([('partner_id', '=', rec.partner_id.id)], limit=1)
            if latest:
                rec.partner_id.sudo().write({'accel_supplier_status': latest.state,
                                             'accel_supplier_rating': latest.overall_score})


class HrSkill(models.Model):
    _inherit = 'hr.skill'

    accel_required_progress = fields.Integer('Required Level (%)', default=50,
                                             help='Minimum proficiency expected for a technician.')
    accel_course_id = fields.Many2one('slide.channel', 'Training Course', help='eLearning course that trains this skill.')


class AccelTrainingMatrix(models.Model):
    _name = 'accel.training.matrix'
    _description = 'Technician Training Matrix (Custom report)'
    _auto = False
    _order = 'employee_id, skill_id'

    employee_id = fields.Many2one('hr.employee', 'Technician', readonly=True, help='Technician.')
    department_id = fields.Many2one('hr.department', 'Department', readonly=True, help='Department.')
    skill_type_id = fields.Many2one('hr.skill.type', 'Skill Type', readonly=True, help='Type of skill.')
    skill_id = fields.Many2one('hr.skill', 'Skill', readonly=True, help='Skill.')
    level_progress = fields.Integer('Current Level (%)', readonly=True, help='Skill level now (%).')
    required_progress = fields.Integer('Required (%)', readonly=True, help='Level required (%).')
    gap = fields.Integer('Gap (%)', readonly=True, aggregator='avg', help='Required minus current. Positive = needs training.')
    status = fields.Selection([('ok', 'Meets requirement'), ('gap', 'Training needed')], readonly=True, help='Meets requirement, or training needed.')
    course_id = fields.Many2one('slide.channel', 'Recommended Course', readonly=True, help='Course recommended to close the gap.')

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT es.id AS id, es.employee_id, e.department_id, es.skill_type_id, es.skill_id,
                       COALESCE(sl.level_progress, 0) AS level_progress,
                       COALESCE(s.accel_required_progress, 0) AS required_progress,
                       GREATEST(COALESCE(s.accel_required_progress, 0) - COALESCE(sl.level_progress, 0), 0) AS gap,
                       CASE WHEN COALESCE(sl.level_progress, 0) >= COALESCE(s.accel_required_progress, 0)
                            THEN 'ok' ELSE 'gap' END AS status,
                       s.accel_course_id AS course_id
                  FROM hr_employee_skill es
                  JOIN hr_employee e ON e.id = es.employee_id AND e.active
                  JOIN hr_skill s ON s.id = es.skill_id
                  LEFT JOIN hr_skill_level sl ON sl.id = es.skill_level_id
            )""" % self._table)


class AccelEngineeringWorkload(models.Model):
    _name = 'accel.engineering.workload'
    _description = 'Engineering Workload by Project (Custom report)'
    _auto = False

    date = fields.Date(readonly=True, help='Date.')
    employee_id = fields.Many2one('hr.employee', 'Engineer', readonly=True, help='Engineer.')
    project_id = fields.Many2one('project.project', 'Project', readonly=True, help='Project.')
    kind = fields.Selection([('logged', 'Hours logged'), ('planned', 'Hours planned (open tasks)')], readonly=True, help='Hours already logged, or planned on open tasks.')
    hours = fields.Float(readonly=True, help='Hours.')

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT aal.id AS id, aal.date, aal.employee_id, aal.project_id, 'logged' AS kind,
                       aal.unit_amount AS hours
                  FROM account_analytic_line aal WHERE aal.project_id IS NOT NULL
                UNION ALL
                SELECT -t.id AS id, COALESCE(t.date_deadline::date, CURRENT_DATE) AS date, emp.id AS employee_id,
                       t.project_id, 'planned' AS kind,
                       COALESCE(t.allocated_hours, 0) / GREATEST(
                           (SELECT COUNT(*) FROM project_task_user_rel r2 WHERE r2.task_id = t.id), 1) AS hours
                  FROM project_task t
                  JOIN project_task_user_rel r ON r.task_id = t.id
                  JOIN res_users u ON u.id = r.user_id
                  JOIN hr_employee emp ON emp.user_id = u.id
                 WHERE t.project_id IS NOT NULL AND t.state NOT IN ('1_done', '1_canceled')
                   AND t.active
            )""" % self._table)
