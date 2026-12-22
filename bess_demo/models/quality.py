from datetime import timedelta

from odoo import fields, models

REPEAT_WINDOW_DAYS = 90
REPEAT_THRESHOLD = 2


class QualityCheck(models.Model):
    _inherit = 'quality.check'

    def write(self, vals):
        res = super().write(vals)
        if vals.get('quality_state') == 'fail':
            self._vt_after_fail()
        return res

    def _vt_after_fail(self):
        """A failed check puts the lot in quarantine, alerts the quality team and,
        if the same part keeps failing, opens a corrective action."""
        Action = self.env['vt.corrective.action']
        since = fields.Datetime.now() - timedelta(days=REPEAT_WINDOW_DAYS)
        for check in self:
            lot = check.lot_id or check.move_line_id.lot_id
            if lot and not lot.vt_quarantine:
                lot.sudo().vt_quarantine = True
                lot.sudo().message_post(body='Quarantined: quality check "%s" failed.' % (check.title or check.name))
            if check.user_id or check.team_id:
                check.activity_schedule(
                    'mail.mail_activity_data_todo', user_id=(check.user_id or self.env.user).id,
                    summary='Quality check failed: %s' % check.product_id.display_name,
                    note='Lot %s has been quarantined.' % (lot.name if lot else 'n/a'))
            if not check.product_id:
                continue
            fails = self.search_count([
                ('product_id', '=', check.product_id.id), ('quality_state', '=', 'fail'),
                ('control_date', '>=', since)])
            if fails >= REPEAT_THRESHOLD:
                Action._raise_for(check.product_id, vendor=lot.vt_vendor_id if lot else False, lot=lot,
                                  source='quality', fail_count=fails)
