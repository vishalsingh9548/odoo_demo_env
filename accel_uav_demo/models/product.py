from odoo import api, fields, models


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    accel_category = fields.Selection([
        ('airframe', 'Airframe & Structure'), ('propulsion', 'Propulsion (Motor/ESC/Prop)'),
        ('avionics', 'Avionics (FC/GPS/Telemetry)'), ('power', 'Power (Battery)'),
        ('payload', 'Payload (Gimbal/Camera/Sensor)'), ('harness', 'Wire Harness & Connectors'),
        ('fasteners', 'Fasteners & Hardware'), ('packaging', 'Packaging'),
        ('subsystem', 'Sub-system'), ('drone', 'Finished Drone'), ('service', 'Service'),
    ], string='UAV Category', help='Business group of the product (platform, subsystem, payload, service...).')
    accel_serial_policy = fields.Selection([
        ('serial', 'Serialized (high-value / sensitive)'),
        ('consumable', 'Non-serialized (consumable)'),
    ], string='Serial Policy', compute='_compute_accel_serial_policy', store=True, help='Serial = every unit is tracked by serial number. Consumable = tracked by quantity only.')
    accel_rnd_account_id = fields.Many2one(
        'account.analytic.account', string='R&D Cost Account',
        help='Analytic account that collects prototype purchases, engineering timesheets '
             'and test costs for this product.')

    @api.depends('tracking', 'type')
    def _compute_accel_serial_policy(self):
        for rec in self:
            if rec.type == 'consu' and rec.tracking == 'serial':
                rec.accel_serial_policy = 'serial'
            else:
                rec.accel_serial_policy = 'consumable'
