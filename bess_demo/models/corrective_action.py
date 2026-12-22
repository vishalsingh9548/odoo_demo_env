from odoo import api, fields, models
from odoo.exceptions import UserError


class VtCorrectiveAction(models.Model):
    _name = 'vt.corrective.action'
    _description = 'Corrective Action (repeat failure)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'create_date desc'

    name = fields.Char(default='New', readonly=True, copy=False)
    product_id = fields.Many2one('product.product', string='Part', required=True, tracking=True)
    vendor_id = fields.Many2one('res.partner', string='Vendor', tracking=True)
    lot_id = fields.Many2one('stock.lot', string='Last Lot / Serial')
    source = fields.Selection([('quality', 'Incoming / in-process QC'), ('ticket', 'Customer ticket'), ('manual', 'Manual')],
                              default='manual', required=True)
    fail_count = fields.Integer(string='Failures', tracking=True)
    description = fields.Text()
    state = fields.Selection([('open', 'Open'), ('eco', 'ECO Raised'), ('closed', 'Closed')],
                             default='open', tracking=True, required=True)
    eco_id = fields.Many2one('mrp.eco', string='ECO', readonly=True, copy=False)
    user_id = fields.Many2one('res.users', string='Owner', default=lambda s: s.env.user)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('vt.corrective.action') or 'New'
        return super().create(vals_list)

    @api.model
    def _raise_for(self, product, vendor=False, lot=False, source='manual', fail_count=0):
        """Opens (or refreshes) the one open corrective action for this part."""
        existing = self.sudo().search([('product_id', '=', product.id), ('state', '!=', 'closed')], limit=1)
        if existing:
            existing.write({'fail_count': max(existing.fail_count, fail_count), 'lot_id': lot.id if lot else existing.lot_id.id})
            return existing
        return self.sudo().create({
            'product_id': product.id, 'vendor_id': vendor.id if vendor else False,
            'lot_id': lot.id if lot else False, 'source': source, 'fail_count': fail_count,
            'description': 'The same part failed %s times. Review the design or the vendor.' % fail_count,
        })

    def action_raise_eco(self):
        self.ensure_one()
        if self.eco_id:
            return self.action_open_eco()
        eco_type = self.env['mrp.eco.type'].search([], limit=1)
        if not eco_type:
            raise UserError('No ECO type is configured.')
        stage = self.env['mrp.eco.stage'].search([('type_ids', 'in', eco_type.id)], order='sequence', limit=1)
        eco = self.env['mrp.eco'].create({
            'name': 'ECO: %s (%s)' % (self.product_id.display_name, self.name),
            'type_id': eco_type.id,
            'stage_id': stage.id,
            'product_tmpl_id': self.product_id.product_tmpl_id.id,
            'user_id': self.env.user.id,
            'note': '<p>Raised from corrective action %s: %s</p>' % (self.name, self.description or ''),
        })
        self.write({'eco_id': eco.id, 'state': 'eco'})
        return self.action_open_eco()

    def action_open_eco(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'mrp.eco', 'res_id': self.eco_id.id,
                'view_mode': 'form', 'target': 'current'}

    def action_close(self):
        self.write({'state': 'closed'})

    def action_reopen(self):
        self.write({'state': 'open'})
