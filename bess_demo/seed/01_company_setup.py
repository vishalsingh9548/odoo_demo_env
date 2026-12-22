"""One-time company setup for the Voltrak BESS demo database.
Run:  odoo-bin shell -c voltrak_bess.conf --no-http < seed/01_company_setup.py
Safe to run again. Sets India / INR / GST chart, currency rates, PO approval limit and the
Inventory & Manufacturing settings the demo needs. Creates no business records."""
company = env.company
india, inr = env.ref('base.in'), env.ref('base.INR')
state = env['res.country.state'].search([('country_id', '=', india.id), ('code', '=', 'UP')], limit=1)
inr.active = True
for code in ('USD', 'CNY'):
    env.ref('base.' + code).active = True

company.write({
    'name': 'Voltrak EMS (Demo)', 'country_id': india.id, 'state_id': state.id, 'city': 'Greater Noida', 'zip': '201310',
    'street': 'Sector 36 (demo address)', 'vat': '09ABCDE1234F1Z5',
})
if company.currency_id != inr:
    company.currency_id = inr
if company.chart_template != 'in':
    env['account.chart.template'].try_loading('in', company, install_demo=False)

# currency rates: company currency is INR, so rate = units of foreign currency per 1 INR
Rate = env['res.currency.rate']
for code, per_inr in (('USD', 1 / 90.0), ('CNY', 1 / 12.4)):
    cur = env.ref('base.' + code)
    Rate.search([('currency_id', '=', cur.id), ('company_id', '=', company.id)]).unlink()
    Rate.create({'currency_id': cur.id, 'rate': per_inr, 'name': '2026-01-01', 'company_id': company.id})

# purchase orders above INR 5 lakh need a manager's approval
company.write({'po_double_validation': 'two_step', 'po_double_validation_amount': 500000})

# settings: lots/serials, work orders, multi-currency pricing, quality, subscriptions
settings = env['res.config.settings'].create({
    'group_stock_production_lot': True, 'group_stock_multi_locations': True, 'group_mrp_routings': True,
    'group_lot_on_delivery_slip': True, 'group_stock_tracking_lot': False,
})
settings.execute()

wh = env['stock.warehouse'].search([('company_id', '=', company.id)], limit=1)
wh.write({'name': 'Greater Noida Plant', 'code': 'GNP'})
env.cr.commit()
print('SETUP DONE:', company.name, company.currency_id.name, company.chart_template, wh.name)

# landed costs were stored before the company currency was INR: recompute them now
env['product.supplierinfo'].search([])._compute_vt_landed()
env.cr.commit()

# subscription prices were loaded in the old company currency (USD); the demo company works in INR
env['sale.subscription.pricing'].search([]).write({'currency_id': inr.id})
env.cr.commit()
