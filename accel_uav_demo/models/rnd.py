from odoo import api, fields, models, tools, _


class AccountAnalyticLine(models.Model):
    _inherit = 'account.analytic.line'

    accel_cost_type = fields.Selection([
        ('purchase', 'Prototype Purchases'), ('timesheet', 'Engineering Timesheets'),
        ('test', 'Test & Certification Costs'), ('other', 'Other'),
    ], string='R&D Cost Type', compute='_compute_accel_cost_type', store=True, readonly=False, help='What kind of R&D cost this is: parts, labour, testing or other.')

    @api.depends('project_id', 'move_line_id')
    def _compute_accel_cost_type(self):
        for rec in self:
            if rec.project_id:
                rec.accel_cost_type = 'timesheet'
            elif rec.move_line_id:
                rec.accel_cost_type = 'purchase'
            else:
                rec.accel_cost_type = rec.accel_cost_type or 'other'


class AccelPrototype(models.Model):
    _name = 'accel.prototype'
    _description = 'Prototype / R&D Project Costing (Custom)'
    _inherit = ['mail.thread', 'mail.activity.mixin']

    name = fields.Char('Prototype', required=True, tracking=True, help='Name of the prototype.')
    product_tmpl_id = fields.Many2one('product.template', 'Product', required=True, tracking=True, help='Product this prototype leads to.')
    project_id = fields.Many2one('project.project', 'R&D Project', help='R&D project for this prototype.')
    analytic_account_id = fields.Many2one('account.analytic.account', 'R&D Cost Account',
                                          related='product_tmpl_id.accel_rnd_account_id', store=True, help='Cost account that collects all R&D spend for this prototype.')
    bom_id = fields.Many2one('mrp.bom', 'Prototype BOM', help='Prototype parts list.')
    budget = fields.Monetary('R&D Budget', tracking=True, help='Money approved for this prototype.')
    purchase_cost = fields.Monetary(compute='_compute_costs', help='Spent on purchased parts.')
    timesheet_cost = fields.Monetary(compute='_compute_costs', help='Spent on engineer time.')
    test_cost = fields.Monetary(compute='_compute_costs', help='Spent on testing.')
    other_cost = fields.Monetary(compute='_compute_costs', help='Any other spend.')
    total_cost = fields.Monetary('Total R&D Spend', compute='_compute_costs', help='Everything spent so far.')
    variance = fields.Monetary('Budget Left', compute='_compute_costs', help='Budget minus spend. Negative = over budget.')
    bom_cost = fields.Monetary('Production BOM Cost (per unit)', compute='_compute_bom_cost', help='What one production unit will cost to build, from the parts list.')
    state = fields.Selection([('design', 'Design'), ('build', 'Build'), ('test', 'Testing'), ('done', 'Frozen / Released')],
                             default='design', tracking=True, help='Design, Build, Testing or Done.')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id, help='Currency used for the amounts.')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.')

    @api.depends('analytic_account_id', 'budget')
    def _compute_costs(self):
        Line = self.env['account.analytic.line'].sudo()
        for rec in self:
            vals = dict.fromkeys(['purchase', 'timesheet', 'test', 'other'], 0.0)
            if rec.analytic_account_id:
                for g in Line._read_group([('account_id', '=', rec.analytic_account_id.id)],
                                          ['accel_cost_type'], ['amount:sum']):
                    vals[g[0] or 'other'] -= g[1]
            rec.purchase_cost, rec.timesheet_cost = vals['purchase'], vals['timesheet']
            rec.test_cost, rec.other_cost = vals['test'], vals['other']
            rec.total_cost = sum(vals.values())
            rec.variance = rec.budget - rec.total_cost

    @api.depends('bom_id')
    def _compute_bom_cost(self):
        for rec in self:
            rec.bom_cost = sum(l.product_id.standard_price * l.product_qty for l in rec.bom_id.bom_line_ids) if rec.bom_id else 0.0

    def action_view_spend(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('R&D Spend'), 'res_model': 'accel.rnd.spend',
                'view_mode': 'list,pivot,graph', 'domain': [('product_tmpl_id', '=', self.product_tmpl_id.id)]}


class AccelRndSpend(models.Model):
    _name = 'accel.rnd.spend'
    _description = 'R&D Spend per Product (Custom report)'
    _auto = False
    _order = 'date desc'

    date = fields.Date(readonly=True, help='Date of the entry.')
    product_tmpl_id = fields.Many2one('product.template', 'Product', readonly=True, help='Product the spend belongs to.')
    account_id = fields.Many2one('account.analytic.account', 'R&D Account', readonly=True, help='R&D cost account.')
    cost_type = fields.Selection([
        ('purchase', 'Prototype Purchases'), ('timesheet', 'Engineering Timesheets'),
        ('test', 'Test & Certification Costs'), ('other', 'Other')], readonly=True, help='Kind of cost.')
    name = fields.Char('Description', readonly=True, help='What the money was spent on.')
    employee_id = fields.Many2one('hr.employee', 'Engineer', readonly=True, help='Engineer or technician.')
    project_id = fields.Many2one('project.project', 'Project', readonly=True, help='Project.')
    amount = fields.Float('Spend (INR)', readonly=True, help='Amount in rupees.')
    hours = fields.Float('Hours', readonly=True, help='Hours.')

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW %s AS (
                SELECT aal.id AS id, aal.date, pt.id AS product_tmpl_id, aal.account_id,
                       aal.accel_cost_type AS cost_type, aal.name, aal.employee_id, aal.project_id,
                       -aal.amount AS amount,
                       CASE WHEN aal.project_id IS NOT NULL THEN aal.unit_amount ELSE 0 END AS hours
                  FROM account_analytic_line aal
                  JOIN product_template pt ON pt.accel_rnd_account_id = aal.account_id
            )""" % self._table)
