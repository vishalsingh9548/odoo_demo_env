# Stage 3a: catalogue modelled on the client's public website (names slightly changed):
#   Programs (platforms, wearables, C2 software), Subsystems, Geospatial & DaaS, Training & Simulation, AMC.
Prod = env['product.template']
root = env.ref('product.product_category_all')
cat = {n: one('product.category', [('name', '=', n)], name=n, parent_id=root.id)
       for n in ('Programs – Platforms', 'Programs – Wearables', 'Subsystems', 'Components – Serialized',
                 'Components – Consumables', 'Software & Command-and-Control', 'Geospatial & Drone-as-a-Service',
                 'Training & Simulation', 'AMC & Field Service')}
uom_unit, uom_hour = env.ref('uom.product_uom_unit'), env.ref('uom.product_uom_hour')

def product(code, name, category, ctype, cost, price=0.0, tracking='none', uom=None, **kw):
    t = Prod.search([('default_code', '=', code)], limit=1)
    if t:
        return t
    vals = dict(name=name, default_code=code, accel_category=ctype, categ_id=cat[category].id, standard_price=cost,
                list_price=price, uom_id=(uom or uom_unit).id, uom_po_id=(uom or uom_unit).id,
                type='consu', is_storable=True, tracking=tracking, sale_ok=bool(price), purchase_ok=True)
    vals.update(kw)
    return Prod.create(vals)

S, C = 'Components – Serialized', 'Components – Consumables'
comp = {}
def add(code, name, categ, ctype, cost, tracking, price=0.0):
    comp[code] = product(code, name, categ, ctype, cost, price, tracking=tracking)
# ---- SERIAL-TRACKED (high-value / sensitive) ----
add('MOT-6215', 'VTOL Lift Motor T-6215 KV170', S, 'propulsion', 9500, 'serial')
add('MOT-U8', 'VTOL Lift Motor U-8 Lite KV135 (Rev 2 replacement)', S, 'propulsion', 11800, 'serial')
add('MOT-PSH', 'Pusher Motor 4130 KV420', S, 'propulsion', 14000, 'serial')
add('MOT-4108', 'Interceptor Motor T-4108 KV380', S, 'propulsion', 5200, 'serial')
add('FCB-H7', 'Flight Controller Board AccelFC-H7', S, 'avionics', 42000, 'serial')
add('GPS-RTK', 'Multi-band RTK/PPK GNSS Module', S, 'avionics', 28000, 'serial', 48000)
add('VPS-CAM', 'Visual Positioning Unit (GNSS-denied nav)', S, 'avionics', 36000, 'serial', 62000)
add('BAT-16', 'LiPo Battery Pack 12S 16Ah', S, 'power', 38000, 'serial')
add('BAT-22', 'LiPo Battery Pack 12S 22Ah', S, 'power', 46000, 'serial')
add('BAT-10', 'LiPo Battery Pack 6S 10Ah', S, 'power', 14500, 'serial')
add('BAT-6S16', 'LiPo Battery Pack 6S 16Ah', S, 'power', 21500, 'serial')
add('GIM-3A', '3-Axis Stabilised Gimbal Unit', S, 'payload', 52000, 'serial')
add('SEN-EOIR', 'PL-01 EO/IR Stabilised Day-Thermal Sensor', S, 'payload', 285000, 'serial')
add('SEN-MAP', 'PL-02 Mapping RGB 45MP Sensor', S, 'payload', 95000, 'serial')
add('SEN-LDR', 'PL-03 LiDAR Sensor (RTK/PPK ready)', S, 'payload', 240000, 'serial')
add('RLY-01', 'PL-04 Airborne Comms Relay Module', S, 'payload', 120000, 'serial')
add('SEEK-01', 'Interceptor Seeker Module', S, 'payload', 68000, 'serial')
add('GCS-TAB', 'Rugged Ground Station Tablet', S, 'avionics', 55000, 'serial')
add('WRB-PCB', 'RF Detection Board (60–6000 MHz)', S, 'avionics', 4200, 'serial')
# ---- NON-SERIALISED (consumables / low value) ----
add('FRM-ACE', 'ACE-V Fuselage & Wing Airframe Set (composite)', C, 'airframe', 95000, 'none')
add('FRM-VNK', 'Interceptor Quad Frame', C, 'airframe', 18000, 'none')
add('SRV-SET', 'Control Surface Servo Set (6)', C, 'airframe', 7800, 'none')
add('PIT-01', 'Pitot & Airspeed Sensor', C, 'avionics', 3600, 'none')
add('ESC-40', 'ESC 40A', C, 'propulsion', 1900, 'none')
add('ESC-60', 'ESC 60A (pusher)', C, 'propulsion', 3200, 'none')
add('PRP-18', 'Carbon VTOL Propeller 18" (pair)', C, 'propulsion', 1400, 'none')
add('PRP-PSH', 'Pusher Propeller 20"', C, 'propulsion', 1900, 'none')
add('PRP-15', 'Carbon Propeller 15" (pair)', C, 'propulsion', 900, 'none')
add('PDB-01', 'Power Distribution Board', C, 'avionics', 2800, 'none')
add('TEL-DL', 'Encrypted Datalink Radio (25 km LOS)', C, 'avionics', 32000, 'none')
add('ANT-GCS', 'GCS Directional Antenna', C, 'avionics', 4500, 'none')
add('GCS-CASE', 'GCS Rugged Case', C, 'packaging', 9000, 'none')
add('HRN-MAIN', 'Wire Harness – Main Power', C, 'harness', 2400, 'none')
add('HRN-FC', 'Wire Harness – Flight Controller', C, 'harness', 1500, 'none')
add('HRN-GIM', 'Wire Harness – Gimbal', C, 'harness', 1100, 'none')
add('CON-M', 'Male Connector XT90 (pack of 10)', C, 'harness', 650, 'none')
add('CON-F', 'Female Connector XT90 (pack of 10)', C, 'harness', 650, 'none')
add('FAS-M3', 'Fastener Kit M3 (SS, 100 pcs)', C, 'fasteners', 380, 'none')
add('FAS-M4', 'Fastener Kit M4 (SS, 100 pcs)', C, 'fasteners', 450, 'none')
add('FAS-LOC', 'Thread-lock & Nylock Kit', C, 'fasteners', 520, 'none')
add('PKG-CASE', 'Transport Hard Case (foam lined)', C, 'packaging', 7200, 'none')
add('PKG-LBL', 'Labels & Warning Stickers Set', C, 'packaging', 150, 'none')
add('WRB-DSP', 'Watch Display & Haptic Module', C, 'avionics', 2800, 'none')
add('WRB-ENC', 'Wearable Enclosure & Strap', C, 'packaging', 900, 'none')
add('WRB-CEL', 'Li-ion Cell 700 mAh', C, 'power', 350, 'none')
for c in comp.values():
    c.sale_ok = bool(c.list_price)

# ---- Sub-systems (manufactured, serialised, also sold standalone) ----
sub = {}
for code, name, price in (('SUB-FCK', 'Flight Controller Kit', 98000), ('SUB-GIM', 'Gimbal Camera Module', 185000),
                          ('SUB-GCS', 'Ground Control Station', 165000)):
    sub[code] = product(code, name, 'Subsystems', 'subsystem', 0, price, tracking='serial', sale_ok=True)
sub['SUB-SWM'] = product('SUB-SWM', 'Swarm Telemetry Link (central, 50 km)', 'Subsystems', 'subsystem', 41000, 55000,
                         tracking='serial', sale_ok=True)

# ---- Finished platforms with variants ----
def attr(name, values):
    a = one('product.attribute', [('name', '=', name)], name=name, create_variant='always', display_type='radio')
    vs = {}
    for v in values:
        vs[v] = env['product.attribute.value'].search([('attribute_id', '=', a.id), ('name', '=', v)], limit=1) or \
            env['product.attribute.value'].create({'attribute_id': a.id, 'name': v})
    return a, vs
a_pay, v_pay = attr('Payload', ['PL-01 EO/IR', 'PL-02 Mapping RGB', 'PL-03 LiDAR', 'PL-04 Comms Relay'])
a_bat, v_bat = attr('Battery', ['Standard 16 Ah', 'Extended 22 Ah'])
a_rng, v_rng = attr('Range class', ['SR – 2 km', 'MR – 10 km'])

def platform(code, name, price, lines, categ='Programs – Platforms', ctype='drone'):
    t = Prod.search([('default_code', '=', code)], limit=1)
    return t or product(code, name, categ, ctype, 0, price, tracking='serial', sale_ok=True,
                        attribute_line_ids=[Command.create({'attribute_id': a.id, 'value_ids': [Command.set([v.id for v in vs.values()])]})
                                            for a, vs in lines])
ace = platform('DRN-ACE', 'ACE-V Hybrid VTOL ISR Drone', 2150000, [(a_pay, v_pay), (a_bat, v_bat)])
vnk = platform('DRN-VNK', 'Vinashak-S Interceptor Drone', 640000, [(a_rng, v_rng)])
wrb = product('WRB-TSW', 'TacSentinel Wearable (drone-awareness watch)', 'Programs – Wearables', 'drone', 0, 78000,
              tracking='serial', sale_ok=True)
EXTRA = {'PL-01 EO/IR': 240000, 'PL-03 LiDAR': 330000, 'PL-04 Comms Relay': 110000, 'Extended 22 Ah': 85000,
         'MR – 10 km': 90000}
for tmpl in (ace, vnk):
    for ptav_ in tmpl.valid_product_template_attribute_line_ids.product_template_value_ids:
        ptav_.price_extra = EXTRA.get(ptav_.name, 0)

# ---- Services, software, DaaS, training, AMC ----
def service(code, name, price, categ, uom=None, **kw):
    t = Prod.search([('default_code', '=', code)], limit=1)
    if t:
        return t
    vals = dict(name=name, default_code=code, accel_category='service', categ_id=cat[categ].id, type='service',
                list_price=price, uom_id=(uom or uom_unit).id, uom_po_id=(uom or uom_unit).id, sale_ok=True, purchase_ok=False)
    vals.update(kw)
    return Prod.create(vals)
G = 'Geospatial & Drone-as-a-Service'
svc = {
    'daas_hr': service('DAAS-HR', 'Drone-as-a-Service – GIS survey (per flight hour)', 18000, G, uom_hour),
    'daas_sqkm': service('DAAS-SQKM', 'Drone-as-a-Service – Mapping survey (per sq km)', 2800, G),
    'twin': service('GIS-TWIN', 'Digital Twin Mapping (per sq km, 2 cm/px)', 4500, G),
    'rtom': service('GIS-RTOM', 'Real-time Ortho-mosaic Service (per day)', 65000, G),
    'gis': service('GIS-CUST', 'Custom GIS Solution (land records / utilities)', 650000, G),
    'train': service('TRN-DOCUS', 'Operator Training & Scoring – DOCUS-T (per trainee)', 12000, 'Training & Simulation'),
    'sim': service('SIM-SUITE', 'Product Simulator Suite licence (annual)', 350000, 'Training & Simulation', recurring_invoice=True),
    'c4x': service('SW-C4X', 'C4X Mission Command & Control licence (annual)', 480000, 'Software & Command-and-Control',
                   recurring_invoice=True),
    'maplink': service('SW-MAPL', 'MapLink-X Encrypted Link Software (annual)', 120000, 'Software & Command-and-Control',
                       recurring_invoice=True),
    'repair': service('SVC-REP', 'Repair / Field Service Visit (per hour)', 6500, 'AMC & Field Service', uom_hour),
    'amc_ace': service('AMC-ACE', 'AMC – ACE-V Hybrid VTOL ISR Drone (annual)', 220000, 'AMC & Field Service', recurring_invoice=True),
    'amc_vnk': service('AMC-VNK', 'AMC – Vinashak-S Interceptor (annual)', 150000, 'AMC & Field Service', recurring_invoice=True),
    'amc_gim': service('AMC-GIM', 'AMC – Gimbal Camera Module (annual)', 45000, 'AMC & Field Service', recurring_invoice=True),
}
commit()

# ---- R&D cost accounts (one per product) ----
plan_an = env['account.analytic.plan'].search([('name', '=', 'R&D Cost Centres')], limit=1) or \
    env['account.analytic.plan'].create({'name': 'R&D Cost Centres'})
for t in (ace, vnk, wrb, sub['SUB-GIM'], sub['SUB-FCK']):
    if not t.accel_rnd_account_id:
        t.accel_rnd_account_id = env['account.analytic.account'].create({'name': 'R&D – %s' % t.name, 'plan_id': plan_an.id})
commit()

# ---- Work centers & equipment ----
WC = {}
for code, name, cost, cap in (('WC-FRM', 'Airframe & Propulsion Assembly', 450, 2), ('WC-HRN', 'Wire Harness Bench', 300, 2),
                              ('WC-AVN', 'Avionics Integration', 650, 1), ('WC-PAY', 'Payload & Gimbal Integration', 650, 1),
                              ('WC-CAL', 'Calibration & Bench Test', 700, 1), ('WC-QC', 'Final QC Station', 500, 1)):
    WC[code] = env['mrp.workcenter'].search([('code', '=', code)], limit=1) or env['mrp.workcenter'].create(
        {'name': name, 'code': code, 'costs_hour': cost, 'time_efficiency': 100, 'default_capacity': cap})
    eq = env['maintenance.equipment'].search([('name', '=', name + ' – Tools')], limit=1) or env['maintenance.equipment'].create(
        {'name': name + ' – Tools', 'location': 'WH-2 Assembly Floor', 'serial_no': 'EQ-' + code})
    WC[code].equipment_ids = [Command.link(eq.id)]
commit()

# ---- Multi-level BOMs (Revision 1) ----
BOM = env['mrp.bom']
def pid(code): return (comp.get(code) or sub.get(code)).product_variant_id.id
def op(name, wc, minutes, seq): return Command.create({'name': name, 'workcenter_id': WC[wc].id, 'time_cycle_manual': minutes, 'sequence': seq})
def ptav(tmpl, val):
    return tmpl.valid_product_template_attribute_line_ids.product_template_value_ids.filtered(lambda p: p.name == val)
def line(code, qty, tmpl=None, val=None):
    v = {'product_id': pid(code), 'product_qty': qty}
    if val:
        v['bom_product_template_attribute_value_ids'] = [Command.set(ptav(tmpl, val).ids)]
    return Command.create(v)
def make_bom(tmpl, code, lines, ops):
    return BOM.search([('product_tmpl_id', '=', tmpl.id), ('code', '=', code)], limit=1) or BOM.create(
        {'product_tmpl_id': tmpl.id, 'code': code, 'product_qty': 1.0, 'type': 'normal',
         'bom_line_ids': lines, 'operation_ids': ops})

make_bom(sub['SUB-FCK'], 'FCK-R1', [line('FCB-H7', 1), line('GPS-RTK', 1), line('TEL-DL', 1), line('HRN-FC', 1),
                                    line('CON-M', 1), line('FAS-M3', 1)],
         [op('Mount & wire FC board', 'WC-AVN', 25, 10), op('GNSS + datalink setup', 'WC-AVN', 20, 20)])
make_bom(sub['SUB-GIM'], 'GIM-R1', [line('GIM-3A', 1), line('HRN-GIM', 1), line('FAS-M3', 1)],
         [op('Assemble gimbal', 'WC-PAY', 30, 10), op('Gimbal calibration', 'WC-CAL', 35, 20)])
make_bom(sub['SUB-GCS'], 'GCS-R1', [line('GCS-TAB', 1), line('ANT-GCS', 1), line('GCS-CASE', 1), line('HRN-MAIN', 1)],
         [op('Assemble GCS & load software', 'WC-AVN', 40, 10)])
make_bom(sub['SUB-SWM'], 'SWM-R1', [line('TEL-DL', 1), line('ANT-GCS', 1), line('HRN-FC', 1)],
         [op('Assemble swarm link', 'WC-AVN', 30, 10)])
make_bom(ace, 'ACE-R1', [
    line('FRM-ACE', 1), line('MOT-6215', 4), line('MOT-PSH', 1), line('ESC-40', 4), line('ESC-60', 1), line('PRP-18', 2),
    line('PRP-PSH', 1), line('SRV-SET', 1), line('PIT-01', 1), line('PDB-01', 1), line('VPS-CAM', 1),
    line('SUB-FCK', 1), line('SUB-GIM', 1), line('HRN-MAIN', 1), line('CON-M', 2), line('CON-F', 2),
    line('FAS-M4', 2), line('FAS-LOC', 1), line('PKG-CASE', 1), line('PKG-LBL', 1),
    line('BAT-16', 1, ace, 'Standard 16 Ah'), line('BAT-22', 1, ace, 'Extended 22 Ah'),
    line('SEN-EOIR', 1, ace, 'PL-01 EO/IR'), line('SEN-MAP', 1, ace, 'PL-02 Mapping RGB'),
    line('SEN-LDR', 1, ace, 'PL-03 LiDAR'), line('RLY-01', 1, ace, 'PL-04 Comms Relay'),
], [op('Airframe & wing assembly', 'WC-FRM', 90, 10), op('Motor, ESC & propeller fitment', 'WC-FRM', 120, 20),
    op('Wire harness & power distribution', 'WC-HRN', 80, 30), op('Avionics integration', 'WC-AVN', 60, 40),
    op('Payload integration', 'WC-PAY', 45, 50), op('Calibration & bench test', 'WC-CAL', 90, 60),
    op('Final QC checklist', 'WC-QC', 60, 70)])
make_bom(vnk, 'VNK-R1', [
    line('FRM-VNK', 1), line('MOT-4108', 4), line('ESC-40', 4), line('PRP-15', 2), line('PDB-01', 1),
    line('SUB-FCK', 1), line('SEEK-01', 1), line('HRN-MAIN', 1), line('CON-M', 1), line('CON-F', 1),
    line('FAS-M3', 2), line('FAS-LOC', 1), line('PKG-CASE', 1), line('PKG-LBL', 1),
    line('BAT-10', 1, vnk, 'SR – 2 km'), line('BAT-6S16', 1, vnk, 'MR – 10 km'),
], [op('Frame & propulsion', 'WC-FRM', 70, 10), op('Harness & power', 'WC-HRN', 50, 20),
    op('Avionics & seeker integration', 'WC-AVN', 75, 30), op('Calibration & bench test', 'WC-CAL', 60, 40),
    op('Final QC checklist', 'WC-QC', 45, 50)])
make_bom(wrb, 'WRB-R1', [line('WRB-PCB', 1), line('WRB-DSP', 1), line('WRB-ENC', 1), line('WRB-CEL', 1), line('FAS-M3', 1)],
         [op('Assemble wearable', 'WC-AVN', 35, 10), op('RF calibration', 'WC-CAL', 25, 20)])
commit()
print('STAGE3a OK products=%s boms=%s' % (Prod.search_count([('default_code', '!=', False)]), BOM.search_count([])))
