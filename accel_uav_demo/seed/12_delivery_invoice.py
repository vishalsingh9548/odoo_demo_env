# Story step 7 (cont.): delivery with serial numbers -> GST invoice -> payment
w2 = wh('WH2')
kavitha, deepak, sunita = user('kavitha.rao'), user('deepak.joshi'), user('sunita.sharma')
so = env['sale.order'].search([('origin', '=', 'TND/2026/0001')], limit=1)
# 4. delivery with serial numbers (pre-handover QC all pass)
pk = so.picking_ids.filtered(lambda p: p.picking_type_code == 'outgoing' and p.state not in ('done', 'cancel'))[:1]
pk.action_assign()
for chk in pk.sudo().check_ids.filtered(lambda c: c.quality_state == 'none'):
    chk.with_user(sunita).do_pass()
print('delivery', pk.name, pk.state, [(m.product_id.default_code, m.lot_id.name) for m in pk.move_line_ids])
pk.move_line_ids.write({'picked': True})
r = pk.with_user(kavitha).button_validate()
print('delivery state', pk.state)
commit()

# 5. invoice with GST, e-way bill data, payment
inv = so.with_user(deepak)._create_invoices()
inv.write({'invoice_date': days(-3), 'invoice_date_due': days(27)})
for f, v in (('l10n_in_mode', '1'), ('l10n_in_vehicle_no', 'TS09EA1234'), ('l10n_in_vehicle_type', 'R' if False else 'R'),
             ('l10n_in_distance', 18)):
    if f in inv._fields:
        try:
            inv[f] = v
        except Exception as e:
            print('skip', f, e)
inv.with_user(deepak).action_post()
print('invoice', inv.name, inv.state, inv.amount_untaxed, inv.amount_tax, inv.amount_total, [l.tax_ids.mapped('name') for l in inv.invoice_line_ids][:1], 'edi:', getattr(inv, 'edi_state', None))
bank = env['account.journal'].search([('type', '=', 'bank')], limit=1)
pay = env['account.payment.register'].with_context(active_model='account.move', active_ids=inv.ids).with_user(deepak).create({
    'journal_id': bank.id, 'payment_date': days(-1), 'amount': inv.amount_total * 0.6})._create_payments()
print('payment', pay.name, pay.amount, 'invoice payment state', inv.payment_state)
commit()
print('STAGE11 OK')
