from odoo import api, fields, models, _


class AccelCertification(models.Model):
    _name = 'accel.certification'
    _description = 'Certification / Test Record (Custom)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'issue_date desc, id desc'

    name = fields.Char('Reference', default='New', copy=False, readonly=True, help='Auto reference number.')
    title = fields.Char('Test / Certificate', required=True, tracking=True, help='Name of the test or certificate (e.g. EMI/EMC test).')
    cert_type = fields.Selection([
        ('environmental', 'Environmental (IP / temperature / vibration)'), ('emi', 'EMI / EMC'),
        ('airworthiness', 'Airworthiness / Flight Safety'), ('battery', 'Battery Safety'),
        ('customer', 'Customer Acceptance'), ('other', 'Other')], default='other', tracking=True, help='Type of record: lab test, certificate or approval.')
    product_tmpl_id = fields.Many2one('product.template', 'Product', required=True, tracking=True, help='Product this record is for.')
    bom_id = fields.Many2one('mrp.bom', 'Product Revision (BOM)', domain="[('product_tmpl_id', '=', product_tmpl_id)]", help='Product revision (parts list) that was tested.')
    revision = fields.Char('Test Revision', default='R1', tracking=True, help='Test round (R1, R2...).')
    lab = fields.Char('Lab / Agency', help='Lab or agency that did the test.')
    issue_date = fields.Date(tracking=True, help='Date the certificate was issued.')
    valid_until = fields.Date(tracking=True, help='Date the certificate / approval expires.')
    state = fields.Selection([('planned', 'Planned'), ('in_test', 'In Test'), ('passed', 'Passed / Certified'),
                              ('failed', 'Failed – corrective action')], default='planned', tracking=True, help='Planned, In test, Passed or Failed.')
    retest_status = fields.Selection([('none', 'No retest needed'), ('required', 'Retest required'),
                                      ('scheduled', 'Retest scheduled'), ('done', 'Retest done')],
                                     default='none', tracking=True, help='Do we need to test again (e.g. after a design change)?')
    retest_of_id = fields.Many2one('accel.certification', 'Retest Of', copy=False, help='Earlier test this one repeats.')
    flight_test_id = fields.Many2one('accel.flight.test', 'Linked Flight Test', help='Flight test linked to this certification.')
    corrective_action = fields.Text(tracking=True, help='What was done to fix a failed test.')
    attachment_ids = fields.Many2many('ir.attachment', string='Reports / Certificates', help='Attach files here (PDFs, photos, reports).')
    notes = fields.Html(help='Free notes for the team.')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.')

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('accel.certification') or 'New'
        return super().create(vals_list)

    def action_pass(self):
        self.write({'state': 'passed'})

    def action_fail(self):
        self.write({'state': 'failed', 'retest_status': 'required'})

    def action_schedule_retest(self):
        for rec in self:
            new = rec.copy({'retest_of_id': rec.id, 'state': 'planned', 'retest_status': 'none',
                            'revision': (rec.revision or 'R1') + '-RT', 'attachment_ids': False})
            rec.retest_status = 'scheduled'
        return True
