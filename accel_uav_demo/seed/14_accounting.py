# Story step 9: accounting – test-lab bill with TDS (R&D cost), interstate + branch invoices, vendor payments, bank statement
deepak, rajesh = user('deepak.joshi'), user('rajesh.menon')
main = env.company
branch = env['res.company'].search([('name', 'like', 'Bengaluru')], limit=1)
(deepak + rajesh).write({'company_ids': [Command.link(branch.id)]})   # finance + MD can switch to the branch company
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
rnd_acc = ace.accel_rnd_account_id
PS = lambda c: env['product.template'].search([('default_code', '=', c)], limit=1)
T = env['account.tax']

lab = env['res.partner'].search([('name', '=', 'Aerotest Labs Pvt Ltd (Demo)')], limit=1) or env['res.partner'].create({
    'name': 'Aerotest Labs Pvt Ltd (Demo)', 'company_type': 'company', 'supplier_rank': 1, 'country_id': env.ref('base.in').id,
    'state_id': env['res.country.state'].search([('country_id.code', '=', 'IN'), ('code', '=', 'TS')], limit=1).id,
    'vat': gst('36', 'AAMCA7788L'), 'city': 'Hyderabad'})
lab.l10n_in_gst_treatment = 'regular'
tst = PS('TST-LAB') or env['product.template'].create({
    'name': 'External Environmental & EMI/EMC Testing Service', 'default_code': 'TST-LAB', 'type': 'service', 'sale_ok': False,
    'purchase_ok': True, 'categ_id': env['product.category'].search([('name', '=', 'Training & Simulation')], limit=1).id,
    'standard_price': 0, 'accel_category': 'service'})
gst_p = T.search([('name', '=', '18% GST P'), ('company_id', '=', main.id)], limit=1)
tds = T.search([('name', 'like', '10% TDS 393(1) SI.6(iii) D(b) PROF P'), ('company_id', '=', main.id)], limit=1)
print('tds tax', tds.name, tds.amount)
def bill(partner, lines, d, ref, taxes=None, analytic=None):
    return env['account.move'].with_user(deepak).create({
        'move_type': 'in_invoice', 'partner_id': partner.id, 'invoice_date': d, 'ref': ref,
        'invoice_line_ids': [Command.create({'product_id': p.product_variant_id.id, 'name': n, 'quantity': q, 'price_unit': pr,
                                             'tax_ids': [Command.set(taxes.ids)] if taxes else False,
                                             **({'analytic_distribution': {str(analytic.id): 100.0}} if analytic else {})})
                             for p, n, q, pr in lines]})
b1 = bill(lab, [(tst, 'Environmental test (IP54, vibration) – ACE-V Rev 2', 1, 185000), (tst, 'EMI/EMC test + retest – ACE-V', 1, 142000)],
          days(-22), 'AL/2026/0331', taxes=gst_p + tds, analytic=rnd_acc)
b1 = env['account.move'].browse(b1.id); b1.action_post()
print('TDS bill', b1.name, b1.amount_untaxed, b1.amount_tax, b1.amount_total)
env['account.analytic.line'].search([('account_id', '=', rnd_acc.id), ('move_line_id.move_id', '=', b1.id)]).write({'accel_cost_type': 'test'})
env['account.analytic.line'].create({'name': 'Field test logistics & permissions (flight test FTR-2)', 'account_id': rnd_acc.id,
                                     'amount': -38500, 'date': days(-24), 'accel_cost_type': 'test'})
commit()

tg = env['res.partner'].search([('name', 'like', 'TerraGIS')], limit=1)
inv_i = env['account.move'].with_user(deepak).create({
    'move_type': 'out_invoice', 'partner_id': tg.id, 'invoice_date': days(-12), 'invoice_date_due': days(18),
    'invoice_line_ids': [Command.create({'product_id': PS('DAAS-HR').product_variant_id.id, 'quantity': 60, 'name': 'DaaS flight hours – Oct survey'}),
                         Command.create({'product_id': PS('GIS-TWIN').product_variant_id.id, 'quantity': 12, 'name': 'Digital twin mapping 12 sq km'})]})
inv_i = env['account.move'].browse(inv_i.id)
print('IGST invoice taxes:', inv_i.invoice_line_ids[0].tax_ids.mapped('name'), 'fp', inv_i.fiscal_position_id.name)
inv_i.action_post()
bsale = env['account.tax'].search([('name', '=', '18% GST S'), ('company_id', '=', branch.id)], limit=1)
inc = env['account.account'].with_company(branch).search([('account_type', '=', 'income')], limit=1)
inv_b = env['account.move'].with_company(branch).create({
    'move_type': 'out_invoice', 'partner_id': tg.id, 'invoice_date': days(-8), 'company_id': branch.id,
    'journal_id': env['account.journal'].search([('type', '=', 'sale'), ('company_id', '=', branch.id)], limit=1).id,
    'invoice_line_ids': [Command.create({'name': 'DaaS – survey package (Bengaluru branch)', 'quantity': 1, 'price_unit': 95000,
                                         'tax_ids': [Command.set(bsale.ids)], 'account_id': inc.id})]})
inv_b = env['account.move'].with_company(branch).browse(inv_b.id)
inv_b.action_post()
print('Branch invoice', inv_b.name, inv_b.company_id.name, inv_b.amount_total, 'GSTIN', branch.vat)
commit()

bank = env['account.journal'].search([('type', '=', 'bank'), ('company_id', '=', main.id)], limit=1)
def pay(m, d, frac=1.0):
    return env['account.payment.register'].with_context(active_model='account.move', active_ids=m.ids).with_user(deepak).create({
        'journal_id': bank.id, 'payment_date': d, 'amount': m.amount_residual * frac})._create_payments()
vbills = env['account.move'].search([('move_type', '=', 'in_invoice'), ('state', '=', 'posted'), ('company_id', '=', main.id)], order='id')
for i, vb in enumerate(vbills):
    if i % 2 == 0:
        pay(vb, days(-20 + i))
pay(inv_i, days(-4), 0.5)
print('vendor bills:', [(v.name, v.payment_state) for v in vbills])
for amt, d, ref in ((3312024.0, days(-1), 'NEFT TSRSC advance WO-2026-07'), (-185000.0, days(-2), 'NEFT Aerotest Labs'),
                    (-65000.0, days(-5), 'Courier & customs charges'), (118000.0, days(-4), 'RTGS TerraGIS part payment'),
                    (-42000.0, days(-6), 'Electricity & lab utilities')):
    env['account.bank.statement.line'].create({'journal_id': bank.id, 'date': d, 'payment_ref': ref, 'amount': amt})
commit()
print('STAGE14 OK')
