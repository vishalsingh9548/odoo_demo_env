# Story step 3: design change – lift motor replaced -> ECO -> BOM Revision 2 -> approvals (R&D Head + QC)
ace = env['product.template'].search([('default_code', '=', 'DRN-ACE')])
arjun, meera, sunita = user('arjun.varma'), user('meera.iyer'), user('sunita.sharma')
sunita.write({'groups_id': [Command.link(env.ref('mrp_plm.group_plm_user').id)]})
etype = env['mrp.eco.type'].search([('name', '=', 'BOM Updates')], limit=1)
stages = etype.stage_ids.sorted('sequence')
st_new, st_prog, st_valid, st_eff = stages[0], stages[1], stages[2], stages[3]
AT = env['mrp.eco.approval.template']
for stg in (st_valid,):
    if not stg.approval_template_ids:
        AT.create({'name': 'R&D Head approval', 'stage_id': stg.id, 'approval_type': 'mandatory', 'user_ids': [Command.set([meera.id])]})
        AT.create({'name': 'QC approval', 'stage_id': stg.id, 'approval_type': 'mandatory', 'user_ids': [Command.set([sunita.id])]})
stages.write({'folded': False})
commit()

def new_eco(name, tmpl, bom, owner, note):
    eco = env['mrp.eco'].with_user(owner).create({'name': name, 'type_id': etype.id, 'product_tmpl_id': tmpl.id,
                                                 'bom_id': bom.id, 'user_id': owner.id, 'note': note, 'stage_id': st_new.id})
    eco.action_new_revision()
    return eco

bom1 = env['mrp.bom'].search([('product_tmpl_id', '=', ace.id), ('code', '=', 'ACE-R1')], limit=1)
old_motor = env['product.product'].search([('default_code', '=', 'MOT-6215')], limit=1)
new_motor = env['product.product'].search([('default_code', '=', 'MOT-U8')], limit=1)
eco = new_eco('ECO-ACE-001: Replace VTOL lift motor T-6215 with U-8 Lite', ace, bom1, arjun,
              '<p><b>Reason:</b> lift motor T-6215 overheated during the 25-minute endurance test (see Flight Test report FTR/2026/0001). '
              'U-8 Lite KV135 gives lower winding temperature and +8% endurance.</p>')
nb = eco.new_bom_id
line = nb.bom_line_ids.filtered(lambda l: l.product_id == old_motor)
line.sudo().write({'product_id': new_motor.id})
nb.sudo().code = 'ACE-R2'
# change sheet + drawing attached to the ECO
for nm, title, rows in (
    ('ECO-ACE-001_Change_Sheet.pdf', 'Engineering Change Sheet – ECO-ACE-001',
     ['Product: ACE-V Hybrid VTOL ISR Drone', 'Change: VTOL lift motor T-6215 KV170  ->  U-8 Lite KV135 (4 nos.)',
      'Reason: overheating at 25 min endurance, corrective action CAPA from flight test',
      'Impact: Propulsion BOM line, ESC tuning, propeller match unchanged', 'Validation: re-run endurance + hover test',
      'Prepared by: Arjun Varma (R&D)   Approvals: R&D Head, QC']),
    ('ACE-V_Motor_Mount_Drawing_RevB.pdf', 'Drawing – Lift motor mount, Rev B (U-8 Lite)',
     ['Drawing no: ACE-V-PRP-014 Rev B', 'Bolt pattern: 4 x M4 on 38 mm PCD', 'Linked in the design software: DESIGN-LINK-ACE-V-PRP-014',
      'Material: Al 7075-T6 anodised'])):
    env['product.document'].create({'name': nm, 'raw': make_pdf(title, rows), 'res_model': 'mrp.eco', 'res_id': eco.id,
                                    'attached_on_mrp': 'bom'})
eco.sudo().message_post(body='Design software link: DESIGN-LINK-ACE-V-PRP-014 (corrective action in R&D tool).')
eco.with_user(arjun).write({'stage_id': st_prog.id})
eco.with_user(arjun).write({'stage_id': st_valid.id})
print('approvals needed:', eco.approval_ids.mapped('name'), 'stage', eco.stage_id.name)
eco.with_user(meera).approve()
eco.with_user(sunita).approve()
eco.invalidate_recordset()
print('approvals:', [(a.name, a.status) for a in eco.approval_ids])
eco.with_user(meera).write({'stage_id': st_eff.id})
eco.with_user(meera).action_apply()
print('ECO state', eco.state, 'new bom active', nb.active, 'old bom active', bom1.active, 'version', nb.version)
commit()

# ECO 2: already effective (history) on the Interceptor, ECO 3: waiting for approvals (live demo)
vnk = env['product.template'].search([('default_code', '=', 'DRN-VNK')])
bomv = env['mrp.bom'].search([('product_tmpl_id', '=', vnk.id)], limit=1)
e2 = new_eco('ECO-VNK-001: Replace M3 fastener kit with M4 on interceptor frame', vnk, bomv, arjun, '<p>Frame vibration found loose M3 screws.</p>')
e2.new_bom_id.sudo().bom_line_ids.filtered(lambda l: l.product_id.default_code == 'FAS-M3').write(
    {'product_id': env['product.product'].search([('default_code', '=', 'FAS-M4')], limit=1).id})
e2.with_user(arjun).write({'stage_id': st_prog.id}); e2.with_user(arjun).write({'stage_id': st_valid.id})
e2.with_user(meera).approve(); e2.with_user(sunita).approve()
e2.with_user(meera).write({'stage_id': st_eff.id}); e2.with_user(meera).action_apply()
fck = env['product.template'].search([('default_code', '=', 'SUB-FCK')])
e3 = new_eco('ECO-FCK-002: Add second connector set to Flight Controller Kit', fck,
             env['mrp.bom'].search([('product_tmpl_id', '=', fck.id)], limit=1), arjun, '<p>Field feedback: connector wear.</p>')
e3.new_bom_id.sudo().bom_line_ids.filtered(lambda l: l.product_id.default_code == 'CON-M').write({'product_qty': 2})
e3.with_user(arjun).write({'stage_id': st_prog.id}); e3.with_user(arjun).write({'stage_id': st_valid.id})
e3.with_user(meera).approve()      # waiting for QC approval – approve live as Sunita
commit()
print('STAGE8 OK', eco.name, e2.name, e3.name)
