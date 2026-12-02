{
    'name': 'AccelUAV Demo – Drone Manufacturing Customizations',
    'version': '18.0.1.0.0',
    'category': 'Manufacturing/Manufacturing',
    'summary': 'Tender tracker, flight-test reports, QC disposition, R&D cost, traceability, AMC, warranty-to-engineering, supplier qualification, management dashboard',
    'description': """
Customizations built on top of standard Odoo 18 Enterprise for AccelUAV Technologies
(drones, sub-systems and Drone-as-a-Service). Everything here is clearly labelled
"(Custom)" in the menus so the client can see the standard vs custom split.
    """,
    'author': 'Cloud Science Labs (demo)',
    'license': 'OPL-1',
    'depends': [
        'base', 'mail', 'sale_management', 'crm', 'purchase', 'purchase_requisition',
        'stock', 'stock_account', 'mrp', 'mrp_plm', 'quality_mrp', 'maintenance',
        'project', 'hr_timesheet', 'helpdesk', 'helpdesk_stock', 'helpdesk_fsm',
        'industry_fsm', 'sale_subscription', 'hr_skills', 'website_slides',
        'hr_attendance', 'account',
    ],
    'data': [
        'security/accel_groups.xml',
        'security/ir.model.access.csv',
        'security/accel_rules.xml',
        'data/accel_data.xml',
        'report/flight_test_report.xml',
        'report/amc_report.xml',
        'views/flight_test_views.xml',
        'views/qc_disposition_views.xml',
        'views/tender_views.xml',
        'views/rnd_views.xml',
        'views/certification_views.xml',
        'views/traceability_views.xml',
        'views/amc_views.xml',
        'views/warranty_views.xml',
        'views/training_lab_views.xml',
        'views/vendor_price_views.xml',
        'views/dashboard_views.xml',
        'views/inherit_views.xml',
        'views/links_views.xml',
        'views/menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'accel_uav_demo/static/src/scss/dashboard.scss',
            'accel_uav_demo/static/src/xml/dashboard.xml',
            'accel_uav_demo/static/src/js/dashboard.js',
            'accel_uav_demo/static/src/js/trace.js',
        ],
    },
    'installable': True,
    'application': True,
}
