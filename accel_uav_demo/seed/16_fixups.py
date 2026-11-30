# Data fix-ups so dashboards show correct numbers
# 1. R&D accounts must live in the default analytic plan (account_id column), otherwise purchase lines are not found
proj_plan = env.ref('analytic.analytic_plan_projects')
rnd = env['account.analytic.account'].search([('name', 'like', 'R&D –')])
old_plan = rnd.plan_id
col = 'x_plan%s_id' % old_plan.id if old_plan and old_plan != proj_plan else None
rnd.write({'plan_id': proj_plan.id})
if col:
    env.cr.execute("UPDATE account_analytic_line SET account_id = %s WHERE account_id IS NULL AND {} IS NOT NULL".format(col), (0,)) if False else None
    env.cr.execute("UPDATE account_analytic_line SET account_id = {c} WHERE account_id IS NULL AND {c} IS NOT NULL".format(c=col))
env.invalidate_all()
# series-order motors are not an R&D cost
b = env['account.move'].search([('ref', '=', 'RM/2026/1177')])
env['account.analytic.line'].search([('move_line_id.move_id', 'in', b.ids)]).unlink()
env['accel.prototype'].search([]).write({'budget': 1800000})
# test-lab lines are "test" costs
lab = env['account.move'].search([('ref', '=', 'AL/2026/0331')])
env['account.analytic.line'].search([('move_line_id.move_id', 'in', lab.ids)]).write({'accel_cost_type': 'test'})
# 2. receipts happened when the POs said (vendor on-time % is meaningful): done = order date + vendor lead time (+ delay for 2 vendors)
for po in env['purchase.order'].search([('state', 'in', ('purchase', 'done'))]):
    for pk in po.picking_ids.filtered(lambda p: p.state == 'done'):
        leads = [l.product_id.seller_ids.filtered(lambda s: s.partner_id == po.partner_id)[:1].delay or 7 for l in po.order_line]
        lead = max(leads or [7])
        late = 3 if po.partner_id.name.startswith(('Shenzhen', 'LensTek')) else 0
        done, sched = po.date_order + _dt.timedelta(days=lead + late), po.date_order + _dt.timedelta(days=lead)
        env.cr.execute("UPDATE stock_picking SET date_done=%s, scheduled_date=%s WHERE id=%s", (done, sched, pk.id))
        env.cr.execute("UPDATE stock_move SET date=%s WHERE picking_id=%s", (done, pk.id))
        env.cr.execute("UPDATE stock_move_line SET date=%s WHERE picking_id=%s", (done, pk.id))
env.invalidate_all()
commit()
S = env['accel.rnd.spend']
print('R&D spend', round(sum(S.search([]).mapped('amount'))))
print([(t.name, round(a)) for t, a in S._read_group([], ['product_tmpl_id'], ['amount:sum'])])
