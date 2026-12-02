import traceback
USERS = {'mgmt': 'rajesh.menon', 'sales': 'priya.nair', 'purchase': 'suresh.reddy', 'stores': 'anil.kumar', 'production': 'vikram.singh',
         'quality': 'sunita.sharma', 'rnd': 'meera.iyer', 'service': 'mohan.das', 'finance': 'deepak.joshi', 'hr': 'anjali.desai'}
for key, login in USERS.items():
    u = user(login)
    try:
        d = env['accel.dashboard'].with_user(u).get_data(key, 'all')
        nb = sum(len(r) for r in d['rows'])
        print('OK  ', key, login, 'kpis=%d blocks=%d' % (len(d['kpis']), nb), [(k['label'], k['value']) for k in d['kpis']][:5])
    except Exception as e:
        env.cr.rollback()
        print('FAIL', key, login, type(e).__name__, str(e)[:200]); print(traceback.format_exc().splitlines()[-4:])
try:
    lot = env['stock.lot'].search([('name', '=', 'DRN-ACE-26-0002')])
    r = env['accel.dashboard'].with_user(user('rajesh.menon')).trace(lot_id=lot.id)
    print('TRACE', r['lot']['status'], len(r['components']), len(r['timeline']), r['cards']['sales'][:2])
    c = env['stock.lot'].search([('name', 'like', 'MOT-U8-26-0005')])
    r = env['accel.dashboard'].with_user(user('rajesh.menon')).trace(lot_id=c.id)
    print('TRACE comp', r['lot']['status'], len(r['used_in']), r['used_in'][:1])
except Exception as e:
    print('FAIL trace', type(e).__name__, e); print(traceback.format_exc().splitlines()[-5:])
