# Stage 3b: vendors + price lists + qualification, customers, opening stock, reorder rules, quality control points
P = env['res.partner']
IN = env.ref('base.in')
def state(code): return env['res.country.state'].search([('country_id', '=', IN.id), ('code', '=', code)], limit=1)
usd, eur, inr = env.ref('base.USD'), env.ref('base.EUR'), env.ref('base.INR')

# ---------------- Vendors (10, new/emerging + established, 2 foreign) ----------------
VENDORS = [
 # key, name, city, state, gst-state, pan, rating, qualification
 ('V1', 'SkyForge Composites Pvt Ltd', 'Pune', 'MH', '27', 'AAGCS4521K', 4.5, 'qualified'),
 ('V2', 'Rotorix Motors & Drives Pvt Ltd', 'Bengaluru', 'KA', '29', 'AABCR7788M', 4.2, 'qualified'),
 ('V3', 'AvionCore Electronics Pvt Ltd', 'Hyderabad', 'TS', '36', 'AAECA3345P', 4.0, 'qualified'),
 ('V4', 'VoltEdge Power Systems (New vendor)', 'Chennai', 'TN', '33', 'AAFCV9012D', 3.6, 'evaluation'),
 ('V5', 'LensTek Imaging Solutions', 'Bengaluru', 'KA', '29', 'AAHCL5566Q', 3.8, 'conditional'),
 ('V6', 'NavSat Positioning Pvt Ltd (New vendor)', 'Hyderabad', 'TS', '36', 'AAJCN2210B', 3.4, 'evaluation'),
 ('V7', 'Shenzhen AeroParts Co. Ltd', 'Shenzhen', None, None, None, 3.9, 'conditional'),
 ('V8', 'Hamburg DroneTech GmbH', 'Hamburg', None, None, None, 4.7, 'qualified'),
 ('V9', 'FastenPro Industrial Supplies', 'Hyderabad', 'TS', '36', 'AAKCF8890H', 4.1, 'qualified'),
 ('V10', 'WireWorks Harness & Cables Pvt Ltd', 'Hyderabad', 'TS', '36', 'AALCW1123G', 4.3, 'qualified'),
]
V = {}
for key, name, city, st, sc, pan, rating, qual in VENDORS:
    vals = {'name': name, 'company_type': 'company', 'city': city, 'supplier_rank': 1,
            'email': 'sales@%s.example' % key.lower(), 'phone': '+91 90000 %05d' % (10000 + int(key[1:]))}
    if st:
        vals.update(country_id=IN.id, state_id=state(st).id, vat=gst(sc, pan))
    else:
        vals['country_id'] = env.ref('base.cn' if key == 'V7' else 'base.de').id
        vals['property_purchase_currency_id'] = (usd if key == 'V7' else eur).id
    V[key] = one('res.partner', [('name', '=', name)], **vals)
commit()

# ---------------- Price lists per component (different price, lead time, MOQ per vendor) ----------------
# (vendor, price multiplier vs internal cost, lead days, MOQ)
CATS = {
 'airframe': [('V1', 1.00, 21, 1), ('V3', 1.12, 14, 1), ('V7', 0.82, 35, 5)],
 'propulsion': [('V2', 1.00, 12, 4), ('V7', 0.78, 30, 8), ('V8', 1.35, 20, 2)],
 'avionics': [('V3', 1.00, 10, 1), ('V8', 1.30, 18, 1), ('V7', 0.85, 28, 5), ('V6', 0.96, 15, 1)],
 'power': [('V4', 0.95, 18, 2), ('V7', 0.80, 32, 4), ('V2', 1.05, 10, 2)],
 'payload': [('V5', 1.00, 25, 1), ('V8', 1.22, 21, 1), ('V7', 0.88, 35, 2)],
 'harness': [('V10', 1.00, 7, 10), ('V9', 1.08, 5, 10), ('V3', 1.20, 7, 5)],
 'fasteners': [('V9', 1.00, 3, 20), ('V10', 1.10, 5, 10), ('V1', 1.15, 7, 10)],
 'packaging': [('V9', 1.00, 4, 10), ('V10', 1.10, 6, 10), ('V1', 1.15, 7, 10)],
}
RATE = {'V7': (usd, 83.5), 'V8': (eur, 90.2)}
SI = env['product.supplierinfo']
for t in env['product.template'].search([('accel_category', 'in', list(CATS)), ('purchase_ok', '=', True)]):
    if SI.search_count([('product_tmpl_id', '=', t.id)]):
        continue
    for vk, mult, lead, moq in CATS[t.accel_category]:
        if vk == 'V6' and t.default_code not in ('GPS-RTK', 'VPS-CAM'):
            continue
        cur, fx = RATE.get(vk, (inr, 1.0))
        SI.create({'partner_id': V[vk].id, 'product_tmpl_id': t.id, 'min_qty': moq, 'delay': lead,
                   'price': round(t.standard_price * mult / fx, 2), 'currency_id': cur.id,
                   'product_code': '%s-%s' % (vk, t.default_code)})
commit()

# ---------------- Supplier qualification records ----------------
Q = env['accel.supplier.qualification']
SCORES = {'V1': (4.6, 4.5, 4.2, 4.6), 'V2': (4.3, 4.2, 4.0, 4.3), 'V3': (4.1, 4.2, 3.8, 4.0), 'V4': (3.6, 3.4, 4.2, 3.2),
          'V5': (3.9, 3.6, 3.7, 4.0), 'V6': (3.4, 3.3, 3.9, 3.0), 'V7': (3.8, 3.2, 4.8, 3.6), 'V8': (4.9, 4.6, 3.2, 4.9),
          'V9': (4.1, 4.5, 4.0, 3.9), 'V10': (4.4, 4.4, 4.0, 4.4)}
NOTES = {'V4': 'New vendor – 2 sample battery packs under cycle-life test; first PO limited to ₹1 L until test passes.',
         'V5': 'Conditional: calibration certificates missing for two sensors; re-audit in 90 days.',
         'V6': 'New vendor – GNSS accuracy under field validation.',
         'V7': 'Import vendor – customs lead time and packaging damage observed on one shipment.'}
for vk, (qs, ds, ps, docs) in SCORES.items():
    qual = [v for v in VENDORS if v[0] == vk][0][7]
    if not Q.search_count([('partner_id', '=', V[vk].id)]):
        Q.create({'partner_id': V[vk].id, 'audit_date': days(-60 - int(vk[1:]) * 3), 'valid_until': days(300),
                  'quality_score': qs, 'delivery_score': ds, 'price_score': ps, 'documentation_score': docs, 'state': qual,
                  'findings': NOTES.get(vk, 'Audit passed – no major findings.'),
                  'components': ', '.join(env['product.supplierinfo'].search([('partner_id', '=', V[vk].id)]).mapped('product_tmpl_id.name')[:3])})
commit()

# ---------------- Customers (government / defence + 2 private GIS) ----------------
CUST = [
 ('Telangana State Remote Sensing Centre (Demo)', 'Hyderabad', 'TS', '36', 'AAATS1001A', 'govt'),
 ('Western Command Trials Cell – Defence Evaluation Unit (Demo)', 'Jodhpur', 'RJ', '08', 'AAAWC2002B', 'defence'),
 ('Maharashtra Land Records Directorate (Demo)', 'Pune', 'MH', '27', 'AAAML3003C', 'govt'),
 ('National Highways Survey Division (Demo)', 'New Delhi', 'DL', '07', 'AAANH4004D', 'govt'),
 ('Andhra Pradesh Forest Mapping Authority (Demo)', 'Vijayawada', 'AP', '37', 'AAAAP5005E', 'govt'),
 ('Central Reserve Technical Wing (Demo)', 'New Delhi', 'DL', '07', 'AAACR6006F', 'defence'),
 ('TerraGIS Solutions Pvt Ltd', 'Bengaluru', 'KA', '29', 'AABCT7007G', 'private'),
 ('GreenAcre Agri-Analytics Pvt Ltd', 'Hyderabad', 'TS', '36', 'AABCG8008H', 'private'),
]
CU = {}
for name, city, st, sc, pan, kind in CUST:
    CU[kind + '_' + name.split()[0]] = one('res.partner', [('name', '=', name)], name=name, company_type='company',
        city=city, country_id=IN.id, state_id=state(st).id, vat=gst(sc, pan), customer_rank=1,
        email='procurement@%s.example' % name.split()[0].lower(),
        comment='Customer type: %s' % kind)
commit()

# ---------------- Opening stock ----------------
wh1, wh2 = env['stock.warehouse'].search([('code', '=', 'WH1')]), env['stock.warehouse'].search([('code', '=', 'WH2')])
def loc(wh, name):
    return env['stock.location'].search([('name', '=', name), ('location_id', '=', wh.lot_stock_id.id)], limit=1)
Quant = env['stock.quant'].with_context(inventory_mode=True)
SERIAL_PREFIX = {}
def lot_names(prod, n):
    start = env['stock.lot'].search_count([('product_id', '=', prod.id)]) + 1
    return ['%s-26-%04d' % (prod.default_code, start + i) for i in range(n)]
def stock_in(code, qty, where, serial_qty=None):
    t = env['product.template'].search([('default_code', '=', code)], limit=1)
    p = t.product_variant_id
    if t.tracking == 'serial':
        for nm in lot_names(p, int(qty)):
            lot = env['stock.lot'].create({'name': nm, 'product_id': p.id, 'company_id': env.company.id})
            Quant.create({'product_id': p.id, 'location_id': where.id, 'lot_id': lot.id, 'inventory_quantity': 1}).action_apply_inventory()
    else:
        Quant.create({'product_id': p.id, 'location_id': where.id, 'inventory_quantity': qty}).action_apply_inventory()

RAW1, CON1 = loc(wh1, 'Raw Materials'), loc(wh1, 'Consumables')
FEED2 = loc(wh2, 'Assembly Feed')
OPEN = [  # code, qty WH1, location, qty WH2
 ('MOT-6215', 10, RAW1), ('MOT-PSH', 4, RAW1), ('MOT-4108', 8, RAW1), ('FCB-H7', 5, RAW1), ('GPS-RTK', 5, RAW1),
 ('VPS-CAM', 3, RAW1), ('BAT-16', 3, RAW1), ('BAT-22', 2, RAW1), ('BAT-10', 4, RAW1), ('BAT-6S16', 2, RAW1),
 ('GIM-3A', 3, RAW1), ('SEN-EOIR', 1, RAW1), ('SEN-MAP', 2, RAW1), ('SEN-LDR', 1, RAW1), ('RLY-01', 1, RAW1),
 ('SEEK-01', 2, RAW1), ('GCS-TAB', 2, RAW1), ('WRB-PCB', 6, RAW1),
 ('FRM-ACE', 3, RAW1), ('FRM-VNK', 3, RAW1), ('SRV-SET', 4, RAW1), ('PIT-01', 6, RAW1), ('ESC-40', 30, RAW1),
 ('ESC-60', 8, RAW1), ('PRP-18', 10, RAW1), ('PRP-PSH', 6, RAW1), ('PRP-15', 8, RAW1), ('PDB-01', 8, RAW1),
 ('TEL-DL', 6, RAW1), ('ANT-GCS', 4, RAW1), ('GCS-CASE', 3, RAW1), ('WRB-DSP', 12, RAW1), ('WRB-ENC', 15, RAW1),
 ('WRB-CEL', 20, RAW1),
 ('HRN-MAIN', 20, CON1), ('HRN-FC', 20, CON1), ('HRN-GIM', 15, CON1), ('CON-M', 25, CON1), ('CON-F', 6, CON1),
 ('FAS-M3', 40, CON1), ('FAS-M4', 30, CON1), ('FAS-LOC', 25, CON1), ('PKG-CASE', 6, CON1), ('PKG-LBL', 4, CON1),
]
for code, qty, where in OPEN:
    stock_in(code, qty, where)
# small buffer already at WH-2 assembly feed
for code, qty in (('FAS-M3', 10), ('FAS-M4', 10), ('FAS-LOC', 6), ('CON-M', 6), ('PKG-LBL', 5)):
    stock_in(code, qty, FEED2)
commit()

# ---------------- Reorder rules (consumables + key raw materials) ----------------
OP = env['stock.warehouse.orderpoint']
buy = env.ref('purchase_stock.route_warehouse0_buy', raise_if_not_found=False) or env['stock.route'].search([('name', 'ilike', 'Buy')], limit=1)
for code, mn, mx in (('ESC-40', 20, 40), ('ESC-60', 4, 10), ('PRP-18', 6, 14), ('PRP-15', 6, 12), ('HRN-MAIN', 10, 30),
                     ('HRN-FC', 10, 30), ('HRN-GIM', 8, 20), ('CON-M', 15, 40), ('CON-F', 15, 40), ('FAS-M3', 20, 60),
                     ('FAS-M4', 20, 50), ('FAS-LOC', 10, 30), ('PKG-CASE', 3, 8), ('PKG-LBL', 6, 15), ('PDB-01', 4, 10),
                     ('FRM-ACE', 2, 5), ('FCB-H7', 2, 6), ('BAT-16', 2, 5)):
    p = env['product.template'].search([('default_code', '=', code)], limit=1).product_variant_id
    if not OP.search_count([('product_id', '=', p.id), ('warehouse_id', '=', wh1.id)]):
        OP.create({'product_id': p.id, 'warehouse_id': wh1.id, 'location_id': wh1.lot_stock_id.id,
                   'product_min_qty': mn, 'product_max_qty': mx, 'trigger': 'manual',
                   'route_id': buy.id if buy else False})
commit()

print('STAGE3b OK vendors=%s supplierinfo=%s' % (len(V), SI.search_count([])))
