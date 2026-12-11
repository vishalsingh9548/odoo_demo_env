from odoo import api, Command, fields, models, _
from .group import GROUP, accel_only, in_group
from odoo.exceptions import UserError

DEFAULT_PARAMS = [
    ('Endurance', 'min', 'ge'), ('Range (link)', 'km', 'ge'), ('Payload carried', 'kg', 'ge'),
    ('Wind speed', 'km/h', 'le'), ('Altitude reached', 'm', 'ge'), ('Battery used', '%', 'le'),
]


class AccelFlightTest(models.Model):
    _name = 'accel.flight.test'
    _description = 'Flight / Field Test Report'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'test_date desc, id desc'

    name = fields.Char('Report No.', default='New', copy=False, readonly=True, tracking=True, help='Auto report number (FTR/2026/xxxx).', groups=GROUP)
    test_type = fields.Selection([
        ('facility', 'Facility / Bench Test'), ('field', 'Field Test'),
        ('endurance', 'Endurance Test'), ('acceptance', 'Customer Trial / Acceptance'),
    ], required=True, default='field', tracking=True, help='Kind of test: acceptance, endurance, trial, etc.', groups=GROUP)
    product_id = fields.Many2one('product.product', 'Drone', required=True, tracking=True,
                                 domain=[('accel_category', '=', 'drone')], help='The drone being tested.', groups=GROUP)
    lot_id = fields.Many2one('stock.lot', 'Unit Serial No.', domain="[('product_id', '=', product_id)]", tracking=True, help='Serial number of the drone being tested.', groups=GROUP)
    production_id = fields.Many2one('mrp.production', 'Manufacturing Order', tracking=True, help='The manufacturing order that built this drone.', groups=GROUP)
    bom_id = fields.Many2one('mrp.bom', 'BOM Used', related='production_id.bom_id', store=True, help='Bill of materials (parts list revision) used to build this drone.', groups=GROUP)
    revision = fields.Char('Design Revision', default='Rev 1', tracking=True, help='Design revision of the drone being tested (e.g. Rev 2).', groups=GROUP)
    test_date = fields.Date(default=fields.Date.context_today, tracking=True, help='Date the flight was done.', groups=GROUP)
    location = fields.Char('Test Site', help='Where the flight was done (field / site name).', groups=GROUP)
    engineer_id = fields.Many2one('res.users', 'Flight Test Engineer', default=lambda s: s.env.user, tracking=True, help='Engineer who ran the test.', groups=GROUP)
    state = fields.Selection([
        ('draft', 'Draft'), ('in_progress', 'In Test'), ('passed', 'Passed'), ('failed', 'Failed'),
    ], default='draft', tracking=True, group_expand='_group_expand_states', help='Draft, In progress, Passed or Failed. Use the buttons at the top.', groups=GROUP)
    line_ids = fields.One2many('accel.flight.test.line', 'test_id', 'Parameters', copy=True, help='The rows to check (target vs actual).', groups=GROUP)
    attachment_ids = fields.Many2many('ir.attachment', string='Logs / Photos / PDF Reports', help='Attach files here (PDFs, photos, reports).', groups=GROUP)
    notes = fields.Html('Observations', help='What you observed during the flight.', groups=GROUP)
    corrective_action = fields.Text('Corrective Action', tracking=True, help='What must be fixed if the test failed.', groups=GROUP)
    retest_of_id = fields.Many2one('accel.flight.test', 'Retest Of', copy=False, help='The earlier failed test this one repeats.', groups=GROUP)
    retest_ids = fields.One2many('accel.flight.test', 'retest_of_id', 'Retests', help='Repeat tests created after a failure.', groups=GROUP)
    retest_count = fields.Integer(compute='_compute_retest_count', help='Number of retests.', groups=GROUP)
    result_summary = fields.Char(compute='_compute_result_summary', help='How many parameters passed out of the total (calculated).', groups=GROUP)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.', groups=GROUP)

    @api.model
    def _group_expand_states(self, states, domain):
        return [k for k, _v in self._fields['state'].selection]

    @api.depends('retest_ids')
    def _compute_retest_count(self):
        for rec in self:
            rec.retest_count = len(rec.retest_ids)

    @api.depends('line_ids.result')
    def _compute_result_summary(self):
        for rec in self:
            total = len(rec.line_ids)
            ok = len(rec.line_ids.filtered(lambda l: l.result == 'pass'))
            rec.result_summary = _('%(ok)s of %(total)s parameters passed', ok=ok, total=total) if total else ''

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('accel.flight.test') or 'New'
            if not vals.get('line_ids'):
                vals['line_ids'] = [Command.create({'name': n, 'uom': u, 'operator': o}) for n, u, o in DEFAULT_PARAMS]
        return super().create(vals_list)

    @api.onchange('production_id')
    def _onchange_production_id(self):
        if self.production_id:
            self.product_id = self.production_id.product_id
            self.lot_id = self.production_id.lot_producing_id or self.lot_id

    @accel_only
    def action_start(self):
        self.write({'state': 'in_progress'})

    @accel_only
    def action_pass(self):
        for rec in self:
            if any(l.result == 'fail' for l in rec.line_ids):
                raise UserError(_('Some parameters have failed – mark the report as Failed instead, or fix the readings.'))
        self.write({'state': 'passed'})

    @accel_only
    def action_fail(self):
        self.write({'state': 'failed'})

    @accel_only
    def action_create_retest(self):
        self.ensure_one()
        new = self.copy({'retest_of_id': self.id, 'state': 'draft', 'test_date': fields.Date.today(),
                         'revision': self.revision})
        new.line_ids.write({'actual': 0.0})
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'res_id': new.id, 'view_mode': 'form'}

    @accel_only
    def action_view_retests(self):
        return {'type': 'ir.actions.act_window', 'res_model': self._name, 'name': _('Retests'),
                'view_mode': 'list,form', 'domain': [('retest_of_id', '=', self.id)]}

    @accel_only
    def action_raise_corrective_action(self):
        self.ensure_one()
        ca = self.env['accel.corrective.action'].create({
            'name': _('Flight test failure %s', self.name),
            'source': 'flight_test', 'product_id': self.product_id.id,
            'description': self.corrective_action or self.result_summary,
            'flight_test_id': self.id,
        })
        return {'type': 'ir.actions.act_window', 'res_model': ca._name, 'res_id': ca.id, 'view_mode': 'form'}


class AccelFlightTestLine(models.Model):
    _name = 'accel.flight.test.line'
    _description = 'Flight Test Parameter'
    _order = 'id'

    test_id = fields.Many2one('accel.flight.test', ondelete='cascade', required=True, help='The flight test this row belongs to.', groups=GROUP)
    name = fields.Char('Parameter', required=True, help='What is measured (e.g. Endurance, Payload).', groups=GROUP)
    uom = fields.Char('Unit', help='Unit of measure (min, km, kg...).', groups=GROUP)
    operator = fields.Selection([('ge', 'Actual ≥ Target'), ('le', 'Actual ≤ Target')], default='ge', required=True, help='Pass rule: actual must be at least the target (>=) or at most the limit (<=).', groups=GROUP)
    target = fields.Float('Target / Limit', help='The required value or the allowed limit.', groups=GROUP)
    actual = fields.Float('Actual', help='The value you measured. The result turns Pass/Fail automatically.', groups=GROUP)
    result = fields.Selection([('pending', 'Pending'), ('pass', 'Pass'), ('fail', 'Fail')],
                              compute='_compute_result', store=True, readonly=False, default='pending', help='Pass or Fail - calculated from Actual vs Target, you can override.', groups=GROUP)
    remark = fields.Char(help='Any comment for this row.', groups=GROUP)

    @api.depends('target', 'actual', 'operator')
    def _compute_result(self):
        for rec in self:
            if not rec.actual and not rec.target:
                rec.result = 'pending'
            elif rec.operator == 'ge':
                rec.result = 'pass' if rec.actual >= rec.target else 'fail'
            else:
                rec.result = 'pass' if rec.actual <= rec.target else 'fail'
