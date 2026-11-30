# GST on products (sales 18% for goods/services, purchase 18%) + GST treatment on partners
T = env['account.tax']
def tax(name, use):
    return T.search([('name', '=', name), ('type_use' if False else 'type_tax_use', '=', use), ('company_id', '=', env.company.id)], limit=1)
s18, p18 = tax('18% GST S', 'sale'), tax('18% GST P', 'purchase')
print('taxes', s18.name, s18.amount_type, p18.name, p18.amount_type)
for t in env['product.template'].search([('default_code', '!=', False)]):
    vals = {}
    if t.sale_ok:
        vals['taxes_id'] = [Command.set(s18.ids)]
    if t.purchase_ok and t.type != 'service':
        vals['supplier_taxes_id'] = [Command.set(p18.ids)]
    if vals:
        t.write(vals)
for p in env['res.partner'].search([('vat', '!=', False)]):
    if 'l10n_in_gst_treatment' in p._fields:
        p.l10n_in_gst_treatment = 'regular'
for p in env['res.partner'].search([('country_id.code', 'in', ('CN', 'DE')), ('supplier_rank', '>', 0)]):
    if 'l10n_in_gst_treatment' in p._fields:
        p.l10n_in_gst_treatment = 'overseas'
commit()
print('TAX OK')
