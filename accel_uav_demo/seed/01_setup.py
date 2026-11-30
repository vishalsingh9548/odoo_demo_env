# Stage 1: GST company data, branch company, currencies, settings, warehouses, locations
inr = env.ref('base.INR')
main = env.ref('base.main_company')
main.partner_id.write({'vat': gst('36'), 'l10n_in_pan': 'AABCA1234F'} if 'l10n_in_pan' in main.partner_id._fields else {'vat': gst('36')})

# --- Currencies + sample exchange rates (rate = units of currency per 1 INR)
for code, per_inr in (('USD', 1 / 83.50), ('EUR', 1 / 90.20)):
    cur = env['res.currency'].with_context(active_test=False).search([('name', '=', code)])
    cur.active = True
    for back, factor in ((60, 1.012), (30, 1.006), (0, 1.0)):
        env['res.currency.rate'].create({'currency_id': cur.id, 'company_id': main.id,
                                         'name': days(-back), 'rate': per_inr * factor})

# --- Global behaviours (what Settings would toggle)
user_grp = env.ref('base.group_user')
for g in ('stock.group_stock_multi_locations', 'stock.group_production_lot', 'stock.group_stock_multi_warehouses',
          'product.group_product_variant', 'uom.group_uom', 'base.group_multi_currency',
          'analytic.group_analytic_accounting', 'mrp.group_mrp_routings', 'purchase_requisition.group_purchase_alternatives',
          'stock.group_adv_location', 'base.group_multi_company', 'stock.group_tracking_lot'):
    try:
        user_grp.implied_ids = [Command.link(env.ref(g).id)]
    except Exception as e:
        print('skip group', g, e)
main.write({'po_double_validation': 'two_step', 'po_double_validation_amount': 100000.0,
            'po_lock': 'lock', 'currency_id': inr.id})
env['ir.config_parameter'].set_param('product.weight_in_lbs', '0')
commit()

# --- Second GST entity (Bengaluru, Karnataka, different GSTIN)
ka = env['res.country.state'].search([('country_id.code', '=', 'IN'), ('code', '=', 'KA')], limit=1)
branch = env['res.company'].search([('name', 'like', 'Bengaluru')], limit=1) or env['res.company'].create({
    'name': 'AccelUAV Technologies Pvt Ltd – Bengaluru Branch', 'country_id': env.ref('base.in').id,
    'state_id': ka.id, 'city': 'Bengaluru', 'zip': '560100', 'street': 'Electronic City Phase 1',
    'currency_id': inr.id, 'vat': gst('29'), 'email': 'blr@accel-demo.com',
    'parent_id': False})
env['account.chart.template'].with_company(branch).try_loading('in', company=branch, install_demo=False)
commit()

# --- Warehouses
wh1 = env.ref('stock.warehouse0')
wh1.write({'name': 'Hyderabad WH-1 (Components & Stores)', 'code': 'WH1'})
wh2 = env['stock.warehouse'].search([('code', '=', 'WH2')], limit=1) or env['stock.warehouse'].create({
    'name': 'Hyderabad WH-2 (Assembly & Finished Goods)', 'code': 'WH2'})
wh2.resupply_wh_ids = [Command.link(wh1.id)]        # internal transfer route WH-1 -> WH-2
commit()

Loc = env['stock.location']
def mk(name, parent, usage='internal', **kw):
    return Loc.search([('name', '=', name), ('location_id', '=', parent.id)], limit=1) or Loc.create(
        dict(name=name, location_id=parent.id, usage=usage, **kw))
for name in ('Raw Materials', 'Consumables', 'QC - Quarantine', 'Scrap Bin'):
    mk(name, wh1.lot_stock_id)
for name in ('Assembly Feed', 'QC - Quarantine', 'Rework', 'Scrap Bin', 'Finished Goods'):
    mk(name, wh2.lot_stock_id)
commit()
print('STAGE1 OK', wh1.name, wh2.name, branch.name, branch.vat)
