# Payments need the journal's Outstanding Receipts / Payments accounts, otherwise Odoo saves them without journal entries.
# Re-register the story payments so receivables / payables are correct and the invoices show the right payment state.
deepak = user('deepak.joshi')
main = env.company
Acc = env['account.account']
rec_acc = Acc.search([('name', '=', 'Outstanding Receipts'), ('company_ids', 'in', main.id)], limit=1) or Acc.search([('name', '=', 'Outstanding Receipts')], limit=1)
pay_acc = Acc.search([('name', '=', 'Outstanding Payments'), ('company_ids', 'in', main.id)], limit=1) or Acc.search([('name', '=', 'Outstanding Payments')], limit=1)
bank = env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', main.id)], limit=1)
bank.inbound_payment_method_line_ids.write({'payment_account_id': rec_acc.id})
bank.outbound_payment_method_line_ids.write({'payment_account_id': pay_acc.id})
env.cr.execute("DELETE FROM account_payment WHERE move_id IS NULL")
env.invalidate_all()
commit()
Move = env['account.move']
def pay(m, d, frac=1.0):
    return env['account.payment.register'].with_context(active_model='account.move', active_ids=m.ids).with_user(deepak).create({
        'journal_id': bank.id, 'payment_date': d, 'amount': round(m.amount_residual * frac, 2)})._create_payments()
inv1 = Move.search([('name', '=', 'INV/26-27/0001'), ('company_id', '=', main.id)])
inv2 = Move.search([('name', '=', 'INV/26-27/0002'), ('company_id', '=', main.id)])
pay(inv1, days(-1), 0.6)
pay(inv2, days(-4), 0.5)
for i, vb in enumerate(Move.search([('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('company_id', '=', main.id)], order='id')):
    if i % 2 == 0:
        pay(Move.browse(vb.id), days(-20 + i))
commit()
for m in Move.search([('move_type', 'in', ('out_invoice', 'in_invoice')), ('state', '=', 'posted')], order='id'):
    print(m.name, m.payment_state, m.amount_total, m.amount_residual)
