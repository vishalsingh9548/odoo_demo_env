from odoo import api, Command, fields, models, _
from odoo.exceptions import UserError


class AccelTender(models.Model):
    _name = 'accel.tender'
    _description = 'Tender / Bid Tracker (Custom)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'submission_date desc, id desc'

    name = fields.Char('Reference', default='New', copy=False, readonly=True, help='Auto number given by the system (TND/2026/xxxx).')
    tender_number = fields.Char('Tender / RFP No.', required=True, tracking=True, help="The customer's own tender / RFP number, as printed on their document.")
    title = fields.Char('Title', required=True, tracking=True, help='Short name of what the customer wants (e.g. "Coastal mapping drones - 2 nos.").')
    partner_id = fields.Many2one('res.partner', 'Department / Customer', required=True, tracking=True, help='The government department or company that floated the tender.')
    lead_id = fields.Many2one('crm.lead', 'CRM Opportunity', help='The CRM lead this tender came from. Fill it so Sales and CRM stay linked.')
    user_id = fields.Many2one('res.users', 'Tender Manager', default=lambda s: s.env.user, tracking=True, help='Person in our team who owns this tender.')
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id, help='Currency used for the amounts.')
    estimated_value = fields.Monetary('Estimated Tender Value', tracking=True, help='Total value of the tender as published by the customer (in rupees).')
    emd_amount = fields.Monetary('EMD Amount', tracking=True, help='Earnest Money Deposit: refundable deposit paid when bidding (usually about 2% of tender value).')
    emd_status = fields.Selection([('not_paid', 'Not paid'), ('paid', 'Paid / BG submitted'),
                                   ('refunded', 'Refunded'), ('forfeited', 'Forfeited')],
                                  default='not_paid', tracking=True, string='EMD Status', help='Has the deposit been paid, or a bank guarantee given? Later: refunded or forfeited.')
    publish_date = fields.Date('Published On', help='Date the customer published the tender.')
    submission_date = fields.Date('Bid Submission Date', tracking=True, help='Last date to submit our bid (filled when you click Submit Bid).')
    trial_date = fields.Date('Trial Date', tracking=True, help='Planned date of the customer trial / demo flight.')
    product_id = fields.Many2one('product.product', 'Trial / Tender Product', tracking=True,
                                 domain=[('accel_category', '=', 'drone')], help='The drone or product being offered for the trial and the tender.')
    tender_qty = fields.Float('Expected Order Qty', default=1.0, help='How many units the customer is expected to order if we win. (The trial unit is always just 1.)')
    mfg_warehouse_id = fields.Many2one('stock.warehouse', 'Build in Warehouse',
                                       help='Warehouse whose manufacturing operation builds the trial unit.')
    trial_production_id = fields.Many2one('mrp.production', 'Trial Unit MO (single unit)', readonly=True, copy=False, help='The one manufacturing order that builds the single trial unit. Created by the Build Trial Unit button.')
    trial_lot_id = fields.Many2one('stock.lot', 'Trial Unit Serial', copy=False, help='Serial number of the trial drone that goes to the customer.')
    trial_result = fields.Selection([('pending', 'Pending'), ('passed', 'Passed'), ('failed', 'Failed')],
                                    default='pending', tracking=True, help='Did the customer accept the trial? Pending until the customer decides.')
    trial_notes = fields.Text('Trial Feedback', help="The customer's feedback after the trial.")
    state = fields.Selection([
        ('draft', 'Identified'), ('bid', 'Bid Submitted'), ('trial', 'Trial'),
        ('won', 'Won'), ('lost', 'Lost')], default='draft', tracking=True, group_expand='_group_expand_states', help='Draft = being prepared, Bid = submitted, Trial = trial unit being built/tested, Won / Lost = final.')
    sale_order_id = fields.Many2one('sale.order', 'Quotation / Order', copy=False, help='The quotation / sales order created from this tender.')
    loss_reason = fields.Char(help='Why we lost the tender (price, spec, delay...).')
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.')

    @api.model
    def _group_expand_states(self, states, domain):
        return [k for k, _v in self._fields['state'].selection]

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('accel.tender') or 'New'
        return super().create(vals_list)

    def action_submit_bid(self):
        self.write({'state': 'bid', 'submission_date': self.submission_date or fields.Date.today()})

    def action_start_trial(self):
        """Defense trial: ONE trial unit is produced by a single MO before any order is confirmed."""
        for rec in self:
            if not rec.product_id:
                raise UserError(_('Set the trial product first.'))
            if not rec.trial_production_id:
                bom = self.env['mrp.bom']._bom_find(rec.product_id)[rec.product_id]
                vals = {'product_id': rec.product_id.id, 'product_qty': 1.0, 'bom_id': bom.id,
                        'origin': rec.name, 'product_uom_id': rec.product_id.uom_id.id}
                if rec.mfg_warehouse_id:
                    vals['picking_type_id'] = rec.mfg_warehouse_id.manu_type_id.id
                mo = self.env['mrp.production'].create(vals)
                rec.trial_production_id = mo
            rec.state = 'trial'

    def action_trial_passed(self):
        self.write({'trial_result': 'passed'})

    def action_trial_failed(self):
        self.write({'trial_result': 'failed'})

    def action_create_quotation(self):
        self.ensure_one()
        if not self.product_id:
            raise UserError(_('Set the product first.'))
        so = self.env['sale.order'].create({
            'partner_id': self.partner_id.id, 'origin': self.name, 'client_order_ref': self.tender_number,
            'opportunity_id': self.lead_id.id,
            'order_line': [Command.create({'product_id': self.product_id.id, 'product_uom_qty': self.tender_qty})],
        })
        self.sale_order_id = so
        return {'type': 'ir.actions.act_window', 'res_model': 'sale.order', 'res_id': so.id, 'view_mode': 'form'}

    def action_won(self):
        self.write({'state': 'won'})

    def action_lost(self):
        self.write({'state': 'lost'})


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    accel_tender_id = fields.Many2one('accel.tender', 'Tender', compute='_compute_accel_tender', store=True,
                                      readonly=False, help='The tender this order came from.')

    @api.depends('origin')
    def _compute_accel_tender(self):
        for so in self:
            so.accel_tender_id = so.accel_tender_id or (
                self.env['accel.tender'].search([('name', '=', so.origin)], limit=1) if so.origin else False)
