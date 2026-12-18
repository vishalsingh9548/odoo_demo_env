from odoo import api, fields, models, tools, _
from odoo.exceptions import UserError

# Steps used when a subcontract BOM has none of its own (a normal PCB assembly line, in order).
DEFAULT_PCB_STEPS = [
    ('Kit check: bare PCB and components received', 'Count and inspect what Voltrak sent. Report any shortage the same day.'),
    ('Solder-paste printing (SMT stencil)', 'Paste printed on the bare board, thickness checked.'),
    ('Pick & place (SMT)', 'Chips, MCU and passive parts placed by machine, lot numbers recorded.'),
    ('Reflow soldering', 'Oven profile as per the approved reflow recipe.'),
    ('AOI: automatic optical inspection', 'Camera check for missing, shifted or bridged parts.'),
    ('Through-hole and connector soldering', 'Connectors, terminals and any manual soldering.'),
    ('Firmware flash and functional test', 'Load Voltrak firmware, run the in-circuit and functional test.'),
    ('Final inspection, serial label and ESD packing', 'Serial / batch label on the board, anti-static packing.'),
]


class VtBomStep(models.Model):
    """One process step the subcontractor follows for a PCB (kept on the subcontract BOM)."""
    _name = 'vt.bom.step'
    _description = 'PCB Process Step (on BOM)'
    _order = 'sequence, id'

    bom_id = fields.Many2one('mrp.bom', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Step', required=True)
    note = fields.Char(string='What the subcontractor does')


class VtProductionStep(models.Model):
    """The same steps on one subcontract manufacturing order. The subcontractor ticks them in the portal."""
    _name = 'vt.production.step'
    _description = 'PCB Process Step (on manufacturing order)'
    _order = 'sequence, id'

    production_id = fields.Many2one('mrp.production', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    name = fields.Char(string='Step', required=True)
    note = fields.Char(string='What the subcontractor does')
    state = fields.Selection([('todo', 'To do'), ('doing', 'In progress'), ('done', 'Done')], default='todo', required=True)
    date_start = fields.Datetime(string='Started')
    date_done = fields.Datetime(string='Finished')
    done_by_id = fields.Many2one('res.partner', string='Updated by')

    def vt_apply(self, action, partner=None):
        """start / done / reopen. Used by the portal buttons (after the access check) and by internal users."""
        new = {'start': 'doing', 'done': 'done', 'reopen': 'todo'}.get(action)
        if not new:
            raise UserError(_('Unknown action.'))
        now = fields.Datetime.now()
        for step in self:
            vals = {'state': new, 'done_by_id': partner.id if partner else self.env.user.partner_id.id}
            if new == 'doing':
                vals.update(date_start=now, date_done=False)
            elif new == 'done':
                vals.update(date_done=now, date_start=step.date_start or now)
            else:
                vals.update(date_start=False, date_done=False)
            step.write(vals)
            picking = step.production_id._get_subcontract_move().picking_id[:1]
            # one batch of boards = one set of steps: keep the other orders of this receipt in step
            if picking:
                siblings = picking._get_subcontract_production().vt_step_ids.filtered(lambda x: x.name == step.name and x != step)
                siblings.write(vals)
            if picking:
                label = {'doing': _('started'), 'done': _('finished'), 'todo': _('re-opened')}[new]
                picking.message_post(body=_('Step "%(s)s" %(a)s.', s=step.name, a=label),
                                     author_id=(partner or self.env.user.partner_id).id, subtype_xmlid='mail.mt_note')


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    vt_step_ids = fields.One2many('vt.bom.step', 'bom_id', string='PCB Process Steps')

    def _vt_step_template(self):
        """(name, note) pairs for a new MO: the BOM's own steps, else the standard PCB line."""
        self.ensure_one()
        if self.vt_step_ids:
            return [(s.name, s.note or '') for s in self.vt_step_ids.sorted(lambda s: (s.sequence, s.id))]
        return DEFAULT_PCB_STEPS


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    vt_step_ids = fields.One2many('vt.production.step', 'production_id', string='Subcontractor Steps', copy=False)
    vt_steps_total = fields.Integer(compute='_compute_vt_steps')
    vt_steps_done = fields.Integer(compute='_compute_vt_steps')

    @api.depends('vt_step_ids.state')
    def _compute_vt_steps(self):
        for mo in self:
            mo.vt_steps_total = len(mo.vt_step_ids)
            mo.vt_steps_done = len(mo.vt_step_ids.filtered(lambda s: s.state == 'done'))

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        for mo in records.filtered(lambda m: m.subcontractor_id and m.bom_id and not m.vt_step_ids):
            tmpl = mo.sudo().bom_id._vt_step_template()
            self.env['vt.production.step'].sudo().create([
                {'production_id': mo.id, 'sequence': 10 * (i + 1), 'name': n, 'note': note}
                for i, (n, note) in enumerate(tmpl)])
        return records

    def _split_productions(self, *args, **kwargs):
        """When boards are recorded one by one the order is split; the new part carries on with the same step progress."""
        res = super()._split_productions(*args, **kwargs)
        for src in self.filtered('vt_step_ids'):
            for new in (res - self).filtered(lambda m: m.subcontractor_id and m.name.split('-')[0] == src.name.split('-')[0]):
                done = {st.name: st for st in src.vt_step_ids}
                for st in new.sudo().vt_step_ids:
                    old_st = done.get(st.name)
                    if old_st and old_st.state != 'todo':
                        st.write({'state': old_st.state, 'date_start': old_st.date_start, 'date_done': old_st.date_done,
                                  'done_by_id': old_st.done_by_id.id})
        return res

    def vt_add_missing_steps(self):
        """Give steps to subcontract orders made before this feature existed."""
        for mo in self.filtered(lambda m: m.subcontractor_id and m.bom_id and not m.vt_step_ids and m.state not in ('done', 'cancel')):
            self.env['vt.production.step'].sudo().create([
                {'production_id': mo.id, 'sequence': 10 * (i + 1), 'name': n, 'note': note}
                for i, (n, note) in enumerate(mo.bom_id._vt_step_template())])


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    vt_is_subcontract_receipt = fields.Boolean(compute='_compute_vt_subcon')
    vt_step_ids = fields.Many2many('vt.production.step', compute='_compute_vt_subcon', string='Subcontractor Steps')
    vt_subcon_progress = fields.Integer(compute='_compute_vt_subcon', string='Subcontractor Progress')
    vt_subcon_status = fields.Selection([
        ('na', 'n/a'), ('waiting', 'Not started'), ('running', 'In production'),
        ('record', 'Steps done, production not recorded'), ('ready', 'Completed, ready to receive'), ('done', 'Received')],
        compute='_compute_vt_subcon', string='Subcontractor Status')
    vt_subcon_late = fields.Boolean(compute='_compute_vt_subcon', string='Late at Subcontractor')
    vt_subcon_late_days = fields.Integer(compute='_compute_vt_subcon')

    @api.depends('picking_type_code', 'state', 'date_deadline', 'move_ids.is_subcontract',
                 'move_ids.move_orig_ids.production_id.vt_step_ids.state',
                 'move_ids.move_orig_ids.production_id.subcontracting_has_been_recorded',
                 'move_ids.move_orig_ids.production_id.state')
    def _compute_vt_subcon(self):
        now = fields.Datetime.now()
        for pick in self:
            is_sub = pick.picking_type_code == 'incoming' and any(m.is_subcontract for m in pick.move_ids)
            pick.vt_is_subcontract_receipt = is_sub
            pick.vt_step_ids = False
            pick.vt_subcon_progress = 0
            pick.vt_subcon_late = False
            pick.vt_subcon_late_days = 0
            if not is_sub:
                pick.vt_subcon_status = 'na'
                continue
            mos = pick._get_subcontract_production().filtered(lambda m: m.state != 'cancel')
            all_steps = mos.vt_step_ids
            steps = mos.filtered('vt_step_ids').sorted('id')[:1].vt_step_ids   # one set shown, all orders are kept in step
            pick.vt_step_ids = steps
            recorded = bool(mos) and all(m._has_been_recorded() for m in mos)
            total = len(all_steps)
            done = len(all_steps.filtered(lambda s: s.state == 'done'))
            started = any(s.state != 'todo' for s in all_steps)
            if pick.state == 'done':
                pick.vt_subcon_status, pick.vt_subcon_progress = 'done', 100
            elif recorded and done == total:
                pick.vt_subcon_status, pick.vt_subcon_progress = 'ready', 100
            else:
                if total:
                    pick.vt_subcon_progress = int(round(100.0 * done / total))
                if total and done == total:
                    pick.vt_subcon_status = 'record'
                elif started or recorded:
                    pick.vt_subcon_status = 'running'
                else:
                    pick.vt_subcon_status = 'waiting'
            if pick.state not in ('done', 'cancel') and pick.date_deadline and pick.date_deadline < now:
                pick.vt_subcon_late = True
                pick.vt_subcon_late_days = max((now - pick.date_deadline).days, 0)

    def _vt_check_subcontractor_done(self):
        """Receipt of PCBs can only be validated after the subcontractor has finished and recorded the work."""
        self.ensure_one()
        mos = self._get_subcontract_production().filtered(lambda m: m.state not in ('done', 'cancel'))
        open_steps = mos.vt_step_ids.filtered(lambda s: s.state != 'done')
        not_recorded = mos.filtered(lambda m: not m._has_been_recorded())
        if not (open_steps or not_recorded):
            return
        shown = self.vt_step_ids
        todo = shown.filtered(lambda s: s.state != 'done').sorted('sequence')
        label = todo[:1].name or ''
        if len(todo) > 1:
            label = _('%(first)s (+%(n)s more)', first=label, n=len(todo) - 1)
        wiz = self.env['vt.subcon.warning'].create({
            'picking_id': self.id,
            'steps_total': len(shown),
            'steps_done': len(shown) - len(todo),
            'open_steps': label,
            'boards_pending': bool(not_recorded),
        })
        return {
            'type': 'ir.actions.act_window',
            'name': _('Waiting for %s', self.partner_id.name or _('the subcontractor')),
            'res_model': 'vt.subcon.warning',
            'res_id': wiz.id,
            'view_mode': 'form',
            'target': 'new',
            'context': {'dialog_size': 'medium'},
        }

    def button_validate(self):
        if not self.env.context.get('vt_skip_subcon_gate'):
            for pick in self.filtered(lambda p: p.picking_type_code == 'incoming' and p.state not in ('done', 'cancel')
                                      and any(m.is_subcontract for m in p.move_ids)):
                warning = pick._vt_check_subcontractor_done()
                if warning:
                    return warning
        return super().button_validate()


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    vt_subcon_status = fields.Selection([
        ('na', 'n/a'), ('waiting', 'Not started'), ('running', 'In production'),
        ('record', 'Steps done, production not recorded'), ('ready', 'Completed, ready to receive'), ('done', 'Received')],
        compute='_compute_vt_subcon', string='Subcontractor Status')
    vt_subcon_progress = fields.Integer(compute='_compute_vt_subcon', string='Subcontractor Progress')

    @api.depends('picking_ids.vt_subcon_status', 'picking_ids.vt_subcon_progress', 'picking_ids.state')
    def _compute_vt_subcon(self):
        order = ['waiting', 'running', 'record', 'ready', 'done']
        for po in self:
            picks = po.picking_ids.filtered(lambda p: p.vt_is_subcontract_receipt and p.state != 'cancel')
            if not picks:
                po.vt_subcon_status, po.vt_subcon_progress = 'na', 0
                continue
            open_p = picks.filtered(lambda p: p.state != 'done')
            if not open_p:
                po.vt_subcon_status, po.vt_subcon_progress = 'done', 100
                continue
            po.vt_subcon_status = min(open_p.mapped('vt_subcon_status'), key=order.index)
            po.vt_subcon_progress = int(sum(open_p.mapped('vt_subcon_progress')) / len(open_p))


class VtSubconScorecard(models.Model):
    """One row per subcontractor: on-time delivery and board reject rate."""
    _name = 'vt.subcon.scorecard'
    _description = 'Subcontractor Scorecard'
    _auto = False
    _order = 'partner_id'

    partner_id = fields.Many2one('res.partner', string='Subcontractor', readonly=True)
    orders_received = fields.Integer(string='Orders Received', readonly=True)
    on_time = fields.Integer(string='On Time', readonly=True)
    late = fields.Integer(string='Late', readonly=True)
    on_time_pct = fields.Float(string='On-time %', readonly=True, digits=(5, 1))
    avg_delay_days = fields.Float(string='Avg Delay (days)', readonly=True, digits=(5, 1))
    boards_checked = fields.Integer(string='Boards Checked', readonly=True)
    boards_failed = fields.Integer(string='Boards Failed', readonly=True)
    reject_pct = fields.Float(string='Reject %', readonly=True, digits=(5, 1))
    open_orders = fields.Integer(string='Open Orders', readonly=True)
    overdue_open = fields.Integer(string='Overdue Now', readonly=True)

    def init(self):
        tools.drop_view_if_exists(self.env.cr, self._table)
        self.env.cr.execute("""
            CREATE OR REPLACE VIEW vt_subcon_scorecard AS (
                WITH sub AS (
                    SELECT sp.id, COALESCE(rp.commercial_partner_id, rp.id) AS partner_id, sp.state, sp.date_done,
                           COALESCE(sp.date_deadline, sp.scheduled_date) AS due
                      FROM stock_picking sp
                      JOIN stock_picking_type spt ON spt.id = sp.picking_type_id AND spt.code = 'incoming'
                      JOIN res_partner rp ON rp.id = sp.partner_id
                     WHERE sp.state <> 'cancel'
                       AND EXISTS (SELECT 1 FROM stock_move sm WHERE sm.picking_id = sp.id AND sm.is_subcontract)
                ), qc AS (
                    SELECT qc.picking_id,
                           COUNT(*) FILTER (WHERE qc.quality_state IN ('pass', 'fail')) AS checked,
                           COUNT(*) FILTER (WHERE qc.quality_state = 'fail') AS failed
                      FROM quality_check qc WHERE qc.picking_id IN (SELECT id FROM sub) GROUP BY qc.picking_id
                )
                SELECT s.partner_id AS id, s.partner_id,
                       COUNT(*) FILTER (WHERE s.state = 'done')::int AS orders_received,
                       COUNT(*) FILTER (WHERE s.state = 'done' AND s.date_done::date <= s.due::date)::int AS on_time,
                       COUNT(*) FILTER (WHERE s.state = 'done' AND s.date_done::date > s.due::date)::int AS late,
                       COALESCE(ROUND(100.0 * COUNT(*) FILTER (WHERE s.state = 'done' AND s.date_done::date <= s.due::date)
                                / NULLIF(COUNT(*) FILTER (WHERE s.state = 'done'), 0), 1), 0)::float AS on_time_pct,
                       COALESCE(ROUND(AVG(GREATEST(s.date_done::date - s.due::date, 0)) FILTER (WHERE s.state = 'done'), 1), 0)::float AS avg_delay_days,
                       COALESCE(SUM(qc.checked), 0)::int AS boards_checked,
                       COALESCE(SUM(qc.failed), 0)::int AS boards_failed,
                       COALESCE(ROUND(100.0 * SUM(qc.failed) / NULLIF(SUM(qc.checked), 0), 1), 0)::float AS reject_pct,
                       COUNT(*) FILTER (WHERE s.state <> 'done')::int AS open_orders,
                       COUNT(*) FILTER (WHERE s.state <> 'done' AND s.due < NOW() AT TIME ZONE 'UTC')::int AS overdue_open
                  FROM sub s LEFT JOIN qc ON qc.picking_id = s.id
                 GROUP BY s.partner_id
            )""")


class VtSubconWarning(models.TransientModel):
    """Small friendly pop-up shown instead of an error when a PCB receipt is not ready to be received."""
    _name = 'vt.subcon.warning'
    _description = 'Subcontractor receipt check'

    picking_id = fields.Many2one('stock.picking', readonly=True)
    steps_total = fields.Integer(readonly=True)
    steps_done = fields.Integer(readonly=True)
    open_steps = fields.Char(readonly=True)
    boards_pending = fields.Boolean(readonly=True)
    body = fields.Html(compute='_compute_body', sanitize=False)

    @api.depends('steps_total', 'steps_done', 'open_steps', 'boards_pending')
    def _compute_body(self):
        from markupsafe import escape
        ok = '<span style="width:22px;height:22px;border-radius:50%;background:#d1fae5;color:#047857;display:inline-flex;align-items:center;justify-content:center;font-weight:700;flex:none;">&#10003;</span>'
        warn = '<span style="width:22px;height:22px;border-radius:50%;background:#fde68a;color:#92400e;display:inline-flex;align-items:center;justify-content:center;font-weight:700;flex:none;">!</span>'
        for rec in self:
            rows = ['<div class="text-muted mb-2">You can validate this receipt once both are done:</div>']
            all_done = rec.steps_total and rec.steps_done >= rec.steps_total
            rows.append('<div class="d-flex align-items-center gap-2 mb-2">%s<span>%s of %s steps done</span></div>'
                        % (ok if all_done else warn, rec.steps_done, rec.steps_total))
            if rec.open_steps:
                rows.append('<div class="d-flex align-items-center gap-2 mb-2">%s<span>Open: %s</span></div>' % (warn, escape(rec.open_steps)))
            if rec.boards_pending:
                rows.append('<div class="d-flex align-items-center gap-2 mb-2">%s<span>Finished boards not recorded</span></div>' % warn)
            rec.body = ''.join(rows)
