from odoo import api, Command, fields, models, _
from .group import GROUP, accel_only, in_group


class HelpdeskTicket(models.Model):
    _inherit = 'helpdesk.ticket'

    accel_failed_component_id = fields.Many2one(
        'product.product', 'Failed Component',
        domain=[('accel_category', 'not in', ('drone', 'service'))], help='Part that failed, if this is a repair.', groups=GROUP, copy=False)
    accel_failed_lot_id = fields.Many2one('stock.lot', 'Failed Component Serial',
                                          domain="[('product_id', '=', accel_failed_component_id)]", help='Serial number of the failed part.', groups=GROUP, copy=False)
    accel_recurrence_count = fields.Integer('Same-component failures', compute='_compute_accel_recurrence', help='How many tickets exist for the same part.', groups=GROUP)
    accel_is_recurring = fields.Boolean('Recurring Failure', compute='_compute_accel_recurrence', help='Tick = the same part has failed more than once.', groups=GROUP)
    accel_ca_id = fields.Many2one('accel.corrective.action', 'Corrective Action (R&D)', copy=False, help='Corrective action sent to R&D for this failure.', groups=GROUP)
    accel_warranty_end = fields.Date(related='lot_id.accel_warranty_end', string='Warranty Until', help='Warranty end date (delivery date plus warranty period).', groups=GROUP)

    @api.depends('accel_failed_component_id')
    def _compute_accel_recurrence(self):
        for t in self:
            if t.accel_failed_component_id and t.id:
                n = self.sudo().search_count([('accel_failed_component_id', '=', t.accel_failed_component_id.id)])
            else:
                n = 0
            t.accel_recurrence_count = n
            t.accel_is_recurring = n >= 2

    def _accel_check_recurrence(self):
        """Recurring failure of the same component → corrective action sent to Engineering."""
        if not in_group(self.env):
            return
        for t in self.sudo():
            if not t.accel_failed_component_id or t.accel_ca_id:
                continue
            tickets = self.sudo().search([('accel_failed_component_id', '=', t.accel_failed_component_id.id)])
            if len(tickets) >= 2:
                existing = self.env['accel.corrective.action'].sudo().search([
                    ('product_id', '=', t.accel_failed_component_id.id), ('source', '=', 'warranty'),
                    ('state', '!=', 'closed')], limit=1)
                ca = existing or self.env['accel.corrective.action'].sudo().create({
                    'name': _('Recurring failure: %s', t.accel_failed_component_id.display_name),
                    'source': 'warranty', 'product_id': t.accel_failed_component_id.id,
                    'description': _('Component failed on %s units in the field.', len(tickets)),
                })
                ca.ticket_ids = [Command.link(x.id) for x in tickets]
                tickets.write({'accel_ca_id': ca.id})

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        res._accel_check_recurrence()
        return res

    def write(self, vals):
        res = super().write(vals)
        if 'accel_failed_component_id' in vals:
            self._accel_check_recurrence()
        return res

    @accel_only
    def action_view_corrective_action(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'accel.corrective.action',
                'res_id': self.accel_ca_id.id, 'view_mode': 'form'}


class AccelCorrectiveAction(models.Model):
    _name = 'accel.corrective.action'
    _description = 'Corrective Action to Engineering'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char(required=True, tracking=True, help='Short title of the problem.', groups=GROUP)
    reference = fields.Char(default='New', copy=False, readonly=True, help='Auto reference number.', groups=GROUP)
    source = fields.Selection([('warranty', 'Warranty / Field failure'), ('flight_test', 'Flight test failure'),
                               ('qc', 'QC failure'), ('other', 'Other')], default='warranty', tracking=True, help='Where the problem was found: field failure, flight test, QC.', groups=GROUP)
    product_id = fields.Many2one('product.product', 'Component / Product', tracking=True, help='Part or product that has the problem.', groups=GROUP)
    description = fields.Text(help='What went wrong.', groups=GROUP)
    root_cause = fields.Text(tracking=True, help='The real cause found by engineering.', groups=GROUP)
    ticket_ids = fields.Many2many('helpdesk.ticket', string='Linked Tickets', help='Customer tickets linked to this problem.', groups=GROUP)
    ticket_count = fields.Integer(compute='_compute_ticket_count', help='Number of linked tickets.', groups=GROUP)
    flight_test_id = fields.Many2one('accel.flight.test', help='Flight test that failed, if any.', groups=GROUP)
    eco_id = fields.Many2one('mrp.eco', 'Engineering Change Order', readonly=True, copy=False, help='Engineering change created to fix the problem.', groups=GROUP)
    responsible_id = fields.Many2one('res.users', 'R&D Owner', tracking=True, help='R&D person who owns the fix.', groups=GROUP)
    state = fields.Selection([('new', 'New'), ('analysis', 'Root-cause analysis'),
                              ('eco', 'ECO raised'), ('closed', 'Closed')], default='new', tracking=True, help='New, Root-cause analysis, ECO raised or Closed.', groups=GROUP)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.', groups=GROUP)

    @api.depends('ticket_ids')
    def _compute_ticket_count(self):
        for rec in self:
            rec.ticket_count = len(rec.ticket_ids)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('reference', 'New') == 'New':
                vals['reference'] = self.env['ir.sequence'].next_by_code('accel.corrective.action') or 'New'
        return super().create(vals_list)

    @accel_only
    def action_analysis(self):
        self.write({'state': 'analysis'})

    @accel_only
    def action_raise_eco(self):
        """Creates an ECO request (Standard PLM) on the affected product's BOM."""
        for rec in self:
            if rec.eco_id:
                continue
            bom = self.env['mrp.bom'].search([('bom_line_ids.product_id', '=', rec.product_id.id)], limit=1)
            eco_type = self.env['mrp.eco.type'].search([], limit=1)
            eco = self.env['mrp.eco'].create({
                'name': _('ECO – %s', rec.name), 'type_id': eco_type.id,
                'bom_id': bom.id, 'product_tmpl_id': bom.product_tmpl_id.id,
                'note': rec.description,
            })
            rec.write({'eco_id': eco.id, 'state': 'eco'})
        return True

    @accel_only
    def action_close(self):
        self.write({'state': 'closed'})

    @accel_only
    def action_view_tickets(self):
        return {'type': 'ir.actions.act_window', 'name': _('Tickets'), 'res_model': 'helpdesk.ticket',
                'view_mode': 'list,form', 'domain': [('id', 'in', self.ticket_ids.ids)]}
