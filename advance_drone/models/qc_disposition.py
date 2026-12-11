from odoo import api, Command, fields, models, _
from .group import GROUP, accel_only, in_group
from odoo.exceptions import UserError


class QualityCheck(models.Model):
    _inherit = 'quality.check'

    disposition_ids = fields.One2many('accel.qc.disposition', 'check_id', 'Failure Dispositions', help='What was decided for failed checks.', groups=GROUP)
    disposition_count = fields.Integer(compute='_compute_disposition_count', help='Number of failure decisions.', groups=GROUP)

    def _compute_disposition_count(self):
        for rec in self:
            rec.disposition_count = len(rec.disposition_ids)

    def do_fail(self):
        res = super().do_fail()
        if not in_group(self.env):
            return res
        for check in self:
            if not check.disposition_ids:
                self.env['accel.qc.disposition'].create(check._accel_disposition_vals())
        return res

    def _accel_disposition_vals(self):
        self.ensure_one()
        production = self.production_id if 'production_id' in self._fields else self.env['mrp.production']
        return {
            'check_id': self.id,
            'product_id': self.product_id.id,
            'lot_id': (self.lot_id or self.move_line_id.lot_id or (self.picking_id.move_line_ids.lot_id if len(self.picking_id.move_line_ids.lot_id) == 1 else self.env['stock.lot'])).id,
            'production_id': production.id,
            'failure_note': self.note or self.title or self.name,
        }

    @accel_only
    def action_open_dispositions(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'name': _('Failure Disposition'),
                'res_model': 'accel.qc.disposition', 'view_mode': 'list,form',
                'domain': [('check_id', '=', self.id)], 'context': {'default_check_id': self.id}}


class AccelQcDisposition(models.Model):
    _name = 'accel.qc.disposition'
    _description = 'QC Failure Disposition'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'id desc'

    name = fields.Char('Reference', default='New', copy=False, readonly=True, help='Auto reference number.', groups=GROUP)
    check_id = fields.Many2one('quality.check', 'Failed Quality Check', tracking=True, help='The quality check that failed.', groups=GROUP)
    product_id = fields.Many2one('product.product', 'Product', required=True, tracking=True, help='Product that failed.', groups=GROUP)
    lot_id = fields.Many2one('stock.lot', 'Serial / Lot', domain="[('product_id', '=', product_id)]", tracking=True, help='Serial / lot that failed.', groups=GROUP)
    production_id = fields.Many2one('mrp.production', 'Manufacturing Order', help='Manufacturing order where it failed.', groups=GROUP)
    qty = fields.Float('Quantity', default=1.0, help='How many units failed.', groups=GROUP)
    failure_note = fields.Text('What failed', tracking=True, help='What exactly failed.', groups=GROUP)
    decision = fields.Selection([('rework', 'REWORK'), ('scrap', 'SCRAP'), ('reuse', 'REUSE (return to stock)')],
                                tracking=True, help='What to do with the failed unit: Rework (fix it), Scrap (discard) or Reuse (return to stock).', groups=GROUP)
    decision_reason = fields.Text('Reason for decision', tracking=True, help='Why QC chose this decision.', groups=GROUP)
    decided_by = fields.Many2one('res.users', readonly=True, tracking=True, help='QC person who decided.', groups=GROUP)
    decision_date = fields.Datetime(readonly=True, help='When the decision was made.', groups=GROUP)
    state = fields.Selection([('draft', 'Awaiting Decision'), ('done', 'Decided & Actioned'), ('cancel', 'Cancelled')],
                             default='draft', tracking=True, help='Awaiting decision, Decided & actioned, or Cancelled.', groups=GROUP)
    rework_mo_id = fields.Many2one('mrp.production', 'Rework MO', readonly=True, copy=False, help='Rework order created for this unit.', groups=GROUP)
    scrap_id = fields.Many2one('stock.scrap', 'Scrap Order', readonly=True, copy=False, help='Scrap order created for this unit.', groups=GROUP)
    reuse_picking_id = fields.Many2one('stock.picking', 'Return-to-Stock Transfer', readonly=True, copy=False, help='Stock transfer that returns the unit to stock.', groups=GROUP)
    recheck_state = fields.Selection([('na', 'n/a'), ('pending', 'Re-check pending'), ('pass', 'Re-check passed')],
                                     default='na', tracking=True, help='Result of the re-check after rework.', groups=GROUP)
    company_id = fields.Many2one('res.company', default=lambda s: s.env.company, help='Which company this record belongs to.', groups=GROUP)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('accel.qc.disposition') or 'New'
        return super().create(vals_list)

    def _current_quant(self):
        self.ensure_one()
        domain = [('product_id', '=', self.product_id.id), ('quantity', '>', 0),
                  ('location_id.usage', '=', 'internal')]
        if self.lot_id:
            domain.append(('lot_id', '=', self.lot_id.id))
        return self.env['stock.quant'].search(domain, limit=1)

    @accel_only
    def action_confirm_decision(self):
        for rec in self:
            if not rec.decision or not rec.decision_reason:
                raise UserError(_('Choose a decision and write the reason – this is kept as the audit trail.'))
            if rec.state != 'draft':
                continue
            getattr(rec, '_do_%s' % rec.decision)()
            rec.write({'state': 'done', 'decided_by': self.env.user.id, 'decision_date': fields.Datetime.now()})
            rec.message_post(body=_('Decision <b>%(d)s</b> taken by %(u)s. Reason: %(r)s',
                                    d=dict(rec._fields['decision'].selection)[rec.decision],
                                    u=self.env.user.name, r=rec.decision_reason))

    @accel_only
    def action_cancel(self):
        self.write({'state': 'cancel'})

    def _do_rework(self):
        """Stock-neutral rework order: consumes the unit, produces it back after rework."""
        self.ensure_one()
        mo = self.env['accel.qc.disposition']._create_rework_mo(self)
        self.write({'rework_mo_id': mo.id, 'recheck_state': 'pending'})

    @api.model
    def _create_rework_mo(self, rec):
        product = rec.product_id
        quant = rec._current_quant()
        wh = quant.location_id.warehouse_id or self.env['stock.warehouse'].search([], limit=1)
        mo = self.env['mrp.production'].create({
            'product_id': product.id, 'product_qty': rec.qty, 'bom_id': False,
            'picking_type_id': wh.manu_type_id.id,
            'product_uom_id': product.uom_id.id,
            'origin': _('Rework %s', rec.name), 'accel_is_rework': True, 'accel_disposition_id': rec.id,
            'move_raw_ids': [Command.create({
                'name': product.display_name, 'product_id': product.id,
                'product_uom_qty': rec.qty, 'product_uom': product.uom_id.id,
                'location_id': (rec._current_quant().location_id or rec.production_id.location_src_id
                                or self.env['stock.location'].search([('usage', '=', 'internal')], limit=1)).id,
                'location_dest_id': self.env['stock.location'].search([('usage', '=', 'production')], limit=1).id,
            })],
        })
        mo.action_confirm()
        if rec.lot_id:
            mo.lot_producing_id = rec.lot_id
            mo.action_assign()
            for ml in mo.move_raw_ids.move_line_ids:
                if ml.product_id == product and ml.lot_id != rec.lot_id:
                    ml.lot_id = rec.lot_id
        return mo

    def _do_scrap(self):
        self.ensure_one()
        quant = self._current_quant()
        if not quant:
            raise UserError(_('No stock found for this product/serial to scrap.'))
        scrap = self.env['stock.scrap'].create({
            'product_id': self.product_id.id, 'lot_id': self.lot_id.id, 'scrap_qty': self.qty,
            'product_uom_id': self.product_id.uom_id.id, 'location_id': quant.location_id.id,
            'origin': self.name,
        })
        scrap.action_validate()
        self.scrap_id = scrap

    def _do_reuse(self):
        self.ensure_one()
        quant = self._current_quant()
        if not quant:
            raise UserError(_('No stock found for this product/serial to return to stock.'))
        wh = quant.location_id.warehouse_id or self.env['stock.warehouse'].search([], limit=1)
        dest = wh.lot_stock_id
        if quant.location_id == dest:
            self.reuse_picking_id = False
            return
        picking = self.env['stock.picking'].create({
            'picking_type_id': wh.int_type_id.id, 'location_id': quant.location_id.id,
            'location_dest_id': dest.id, 'origin': self.name,
            'move_ids': [Command.create({
                'name': self.product_id.display_name, 'product_id': self.product_id.id,
                'product_uom_qty': self.qty, 'product_uom': self.product_id.uom_id.id,
                'location_id': quant.location_id.id, 'location_dest_id': dest.id,
            })],
        })
        picking.action_confirm()
        picking.action_assign()
        for ml in picking.move_line_ids:
            ml.quantity = self.qty
            if self.lot_id:
                ml.lot_id = self.lot_id
        picking.button_validate()
        self.reuse_picking_id = picking

    @accel_only
    def action_recheck_passed(self):
        self.write({'recheck_state': 'pass'})
        for rec in self:
            rec.message_post(body=_('Re-check after rework: PASSED.'))


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    accel_is_rework = fields.Boolean('Rework Order (QC)', copy=False,
                                     help='Created by a QC failure disposition: the same serial is taken apart/re-adjusted and returned.', groups=GROUP)
    accel_disposition_id = fields.Many2one('accel.qc.disposition', 'QC Disposition', copy=False, help='The QC failure decision linked to this order.', groups=GROUP)

    def _check_sn_uniqueness(self):
        # A rework order hands back the very same unit, so the "serial already produced" rule must not apply.
        if in_group(self.env) and self.accel_is_rework:
            return
        return super()._check_sn_uniqueness()
