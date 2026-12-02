#!/bin/bash
# Rebuilds the AccelUAV demo database from scratch (long run). Uses /home/csl/Desktop/odoo_18/accel_demo.conf
set -e
ROOT=/home/csl/Desktop/odoo_18
MOD=$ROOT/demo_modules/odoo_demo_env/accel_uav_demo
export PYTHONPATH=$ROOT/myenv_18/lib/python3.12/site-packages
cd $ROOT
ODOO="/usr/bin/python3.12 -s odoo/odoo-bin"
SHELL_RUN() { cat $MOD/seed/common.py $MOD/seed/$1 | $ODOO shell -c accel_demo.conf -d accel_demo --no-http; }
dropdb --if-exists accel_demo
$ODOO -c accel_demo.conf -d accel_demo -i base --stop-after-init
# company must be India before accounting is installed (loads the India chart + GST)
echo "env=env(su=True); c=env.ref('base.main_company'); c.write({'name':'AccelUAV Technologies Pvt Ltd','country_id':env.ref('base.in').id,'state_id':env['res.country.state'].search([('country_id.code','=','IN'),('code','=','TS')],limit=1).id,'city':'Hyderabad','zip':'500081','street':'Plot 42, Hitech City Road, Madhapur','currency_id':env.ref('base.INR').id}); env.ref('base.INR').active=True; env.cr.commit()" | $ODOO shell -c accel_demo.conf -d accel_demo --no-http
MODS="sale_management,crm,purchase,purchase_requisition,purchase_stock,purchase_mrp,sale_mrp,stock,stock_barcode,mrp,mrp_plm,mrp_workorder,mrp_account,quality_control,quality_mrp,quality_control_worksheet,quality_mrp_workorder,maintenance,project,hr_timesheet,helpdesk,helpdesk_stock,helpdesk_fsm,industry_fsm,industry_fsm_stock,sale_subscription,sale_project,sale_timesheet,project_enterprise,account_accountant,l10n_in,l10n_in_edi,l10n_in_edi_ewaybill,l10n_in_reports,l10n_in_reports_gstr,account_budget,hr_expense,hr,hr_attendance,hr_timesheet_attendance,hr_payroll,hr_payroll_account,l10n_in_hr_payroll,l10n_in_hr_payroll_account,hr_recruitment,hr_holidays,hr_appraisal,website_slides,hr_skills,hr_skills_slides,documents,sign,knowledge,spreadsheet_dashboard,spreadsheet_dashboard_documents,stock_account,l10n_in_withholding,l10n_in_reports_tds_tcs,l10n_in_withholding_payment,accel_uav_demo"
$ODOO -c accel_demo.conf -d accel_demo -i "$MODS" --stop-after-init
for f in 01_setup 02_users_hr 03_products_boms 03b_taxes 04_partners_stock 05_quality_points 06_tender_rnd 07_prototype_purchase 07b_purchase_approval 07c_purchase_more 08_eco 09_trial_build 10_qc_flight 11_order_delivery_invoice 12_delivery_invoice 13_aftersales 14_accounting 15_hr 16_fixups 17_reconcile_payments 18_home_knowledge; do
  echo ">>> $f"; SHELL_RUN $f.py
done
pg_dump -Fc accel_demo > $MOD/accel_demo.dump
echo "Done. Start with: $ODOO -c accel_demo.conf  (http://localhost:8099)"
