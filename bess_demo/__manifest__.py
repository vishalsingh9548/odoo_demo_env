# Manifest = the module's "ID card": its name, what it needs installed first, and which files to load.
{
    'name': 'Voltrak BESS Demo',
    'version': '18.0.1.0.0',
    'summary': 'Enquiry-to-AMC journey for a BESS maker: capacity quotes, shortage RFQs, PCB subcontracting, incoming QC, serial traceability, role dashboards',
    'description': """
Voltrak BESS Demo
=================
Standard Odoo 18 Enterprise apps, configured for a battery energy storage (BESS) manufacturer,
plus a small amount of custom code for the things standard Odoo does not do:

* Traceability by serial (chip lot -> PCB batch -> cabinet -> customer -> tickets)
* Stock check on the quote and one-click RFQ for shortages (3-vendor comparison)
* BOM import from Excel, design / Gerber / firmware files on the BOM
* Vendor landed-cost comparison and vendor reject rate
* Warranty from the serial number, quarantine on failed QC, repeat-failure corrective actions and ECO
* Eight role dashboards
""",
    'author': 'Cloud Science Labs',
    'category': 'Manufacturing',
    'license': 'LGPL-3',
    'depends': [
        'crm', 'sale_crm', 'sale_management', 'sale_margin', 'sale_stock', 'sale_subscription', 'sign',
        'stock', 'mrp', 'mrp_plm', 'mrp_subcontracting', 'mrp_subcontracting_purchase', 'mrp_workorder',
        'quality_control', 'quality_mrp_workorder',
        'purchase', 'purchase_stock', 'purchase_requisition',
        'helpdesk', 'helpdesk_stock', 'repair', 'industry_fsm',
        'delivery', 'delivery_shiprocket',
        'account_accountant', 'l10n_in', 'l10n_in_edi', 'l10n_in_edi_ewaybill',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence.xml',
        'data/config_data.xml',
        'data/amc_data.xml',
        'report/amc_report.xml',
        'views/amc_views.xml',
        'views/bess_views.xml',
        'views/subcontract_views.xml',
        'views/dashboard_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'bess_demo/static/src/js/vt_dashboard.js',
            'bess_demo/static/src/js/vt_trace.js',
            'bess_demo/static/src/xml/vt_dashboard.xml',
            'bess_demo/static/src/xml/vt_trace.xml',
            'bess_demo/static/src/scss/vt_dashboard.scss',
            'bess_demo/static/src/scss/vt_trace.scss',
        ],
    },
    'installable': True,
    'application': True,
}
