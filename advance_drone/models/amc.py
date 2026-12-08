import datetime

from dateutil.relativedelta import relativedelta

from odoo import api, Command, fields, models, _
from .group import GROUP, accel_only, in_group
from odoo.exceptions import UserError


class AccelAmcChecklist(models.Model):
    _name = 'accel.amc.checklist'
    _description = 'AMC / Pre-use Checklist Template'

    name = fields.Char(required=True, help='Name of the checklist (e.g. ACE-V pre-use checklist).', groups=GROUP)
    product_id = fields.Many2one('product.template', 'Applies to Product', help='Product this applies to.', groups=GROUP)
    item_ids = fields.One2many('accel.amc.checklist.item', 'checklist_id', 'Check Items', copy=True, help='Check items in this list.', groups=GROUP)


class AccelAmcChecklistItem(models.Model):
    _name = 'accel.amc.checklist.item'
    _description = 'Checklist item'
    _order = 'sequence, id'

    checklist_id = fields.Many2one('accel.amc.checklist', ondelete='cascade', help='The checklist these items belong to.', groups=GROUP)
    sequence = fields.Integer(default=10, help='Order of the item (small number first).', groups=GROUP)
    name = fields.Char('Check', required=True, help='What the technician must check.', groups=GROUP)
    expected = fields.Char('Expected / Limit', help='What the correct reading or condition should be.', groups=GROUP)


class AccelAmcContract(models.Model):
    _name = 'accel.amc.contract'
    _description = 'AMC Contract'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'start_date desc'

    name = fields.Char('Contract', default='New', copy=False, readonly=True, help='Auto contract number.', groups=GROUP)
    partner_id = fields.Many2one('res.partner', 'Customer', required=True, tracking=True, help='Customer covered by this AMC.', groups=GROUP)
    start_date = fields.Date(required=True, default=fields.Date.context_today, tracking=True, help='Date the AMC starts.', groups=GROUP)
    term_months = fields.Integer('Term (months)', default=12, tracking=True, help='How many months the AMC runs (12 = one year).', groups=GROUP)
    end_date = fields.Date(compute='_compute_end_date', store=True, help='Calculated: start date plus term.', groups=GROUP)
    technician_id = fields.Many2one('res.users', 'Default Field Engineer', help='Field engineer who normally does the visits.', groups=GROUP)
    sale_order_id = fields.Many2one('sale.order', 'AMC Fee Order (Subscription)', help='The sales order this AMC was created from (or the AMC fee order).', groups=GROUP)
    line_ids = fields.One2many('accel.amc.line', 'contract_id', 'Covered Units', copy=True, help='Drones/units covered by this AMC.', groups=GROUP)
    state = fields.Selection([('draft', 'Draft'), ('running', 'Running'), ('expired', 'Expired')],
                             default='draft', tracking=True, help='Draft, Running (visits generated) or Expired.', groups=GROUP)
    task_ids = fields.One2many('project.task', 'accel_amc_contract_id', 'Service Visits', help='The service visits (field service tasks) for this AMC.', groups=GROUP)
    visit_count = fields.Integer(compute='_compute_visit_count', help='Number of service visits.', groups=GROUP)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.', groups=GROUP)

    @api.depends('start_date', 'term_months')
    def _compute_end_date(self):
        for rec in self:
            rec.end_date = rec.start_date + relativedelta(months=rec.term_months) if rec.start_date else False

    def _compute_visit_count(self):
        for rec in self:
            rec.visit_count = len(rec.task_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('accel.amc.contract') or 'New'
        return super().create(vals_list)

    @accel_only
    def action_start(self):
        self.write({'state': 'running'})
        self.action_generate_visits()

    @accel_only
    def action_generate_visits(self):
        """One FSM task per trigger interval for each covered unit (skips visits already generated)."""
        project = self.env['project.project'].search([('is_fsm', '=', True)], limit=1)
        if not project:
            raise UserError(_('No Field Service project found.'))
        for rec in self:
            for line in rec.line_ids:
                existing = set(line.task_ids.mapped('accel_visit_month'))
                step = int(line.trigger_months)
                for month in range(step, rec.term_months + 1, step):
                    if month in existing:
                        continue
                    when = rec.start_date + relativedelta(months=month)
                    self.env['project.task'].create({
                        'name': _('AMC visit M%(m)s – %(p)s %(s)s', m=month, p=line.product_id.name,
                                  s=line.lot_id.name or ''),
                        'project_id': project.id, 'is_fsm': True, 'partner_id': rec.partner_id.id,
                        'user_ids': [Command.set(rec.technician_id.ids)] if rec.technician_id else False,
                        'planned_date_begin': datetime.datetime.combine(when, datetime.time(4, 30)),
                        'date_deadline': datetime.datetime.combine(when, datetime.time(12, 0)),
                        'date_assign': False,
                        'accel_lot_id': line.lot_id.id, 'accel_amc_contract_id': rec.id,
                        'accel_amc_line_id': line.id, 'accel_visit_month': month,
                        'description': line._checklist_html(),
                    })
        return True

    @accel_only
    def action_view_visits(self):
        return {'type': 'ir.actions.act_window', 'name': _('Service Visits'), 'res_model': 'project.task',
                'view_mode': 'list,kanban,form', 'domain': [('accel_amc_contract_id', '=', self.id)],
                'context': {'default_is_fsm': True}}

    @accel_only
    def action_print_checklist(self):
        return self.env.ref('advance_drone.action_report_amc_checklist').report_action(self)


class AccelAmcLine(models.Model):
    _name = 'accel.amc.line'
    _description = 'AMC covered unit'

    contract_id = fields.Many2one('accel.amc.contract', ondelete='cascade', required=True, help='The AMC contract.', groups=GROUP)
    partner_id = fields.Many2one(related='contract_id.partner_id', store=True, help='Customer (from the contract).', groups=GROUP)
    product_id = fields.Many2one('product.product', 'Product', required=True, help='Product covered (e.g. ACE-V drone).', groups=GROUP)
    lot_id = fields.Many2one('stock.lot', 'Unit Serial', domain="[('product_id', '=', product_id)]", help='Serial number of the covered unit.', groups=GROUP)
    trigger_months = fields.Selection([('1', 'Every 1 month (OEM trigger)'), ('3', 'Every 3 months'),
                                       ('6', 'Every 6 months'), ('12', 'Yearly')], default='6', required=True, help='How often a visit happens (every 1, 3, 6 or 12 months).', groups=GROUP)
    checklist_id = fields.Many2one('accel.amc.checklist', 'Pre-use / Service Checklist', help='Checklist the technician uses on each visit.', groups=GROUP)
    task_ids = fields.One2many('project.task', 'accel_amc_line_id', help='The service visits (field service tasks) for this AMC.', groups=GROUP)
    next_visit = fields.Date(compute='_compute_next_visit', help='Date of the next pending visit (calculated).', groups=GROUP)

    def _compute_next_visit(self):
        for rec in self:
            pending = rec.task_ids.filtered(lambda t: not t.is_closed and t.date_deadline)
            rec.next_visit = min(pending.mapped(lambda t: t.date_deadline.date() if hasattr(t.date_deadline, 'date') else t.date_deadline)) if pending else False

    def _checklist_html(self):
        self.ensure_one()
        items = ''.join('<li>%s %s</li>' % (i.name, ('– ' + i.expected) if i.expected else '')
                        for i in self.checklist_id.item_ids)
        return '<p><b>Pre-use / service checklist: %s</b></p><ul>%s</ul>' % (self.checklist_id.name or '', items)


class ProjectTask(models.Model):
    _inherit = 'project.task'

    accel_lot_id = fields.Many2one('stock.lot', 'Unit Serial No.', help='Serial number of the unit being serviced.', groups=GROUP, copy=False)
    accel_amc_contract_id = fields.Many2one('accel.amc.contract', 'AMC Contract', copy=False, help='AMC contract this visit belongs to.', groups=GROUP)
    accel_amc_line_id = fields.Many2one('accel.amc.line', copy=False, help='Covered unit this visit is for.', groups=GROUP)
    accel_visit_month = fields.Integer('AMC Visit Month', copy=False, help='Which month of the contract this visit is (6 = sixth month).', groups=GROUP)
    accel_failed_component_id = fields.Many2one('product.product', 'Failed Component', help='Part that failed, if this is a repair.', groups=GROUP, copy=False)
    accel_repair_notes = fields.Text('Repair Notes', help='What was repaired or replaced.', groups=GROUP, copy=False)
