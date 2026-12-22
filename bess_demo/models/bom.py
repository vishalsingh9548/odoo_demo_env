from odoo import fields, models


class VtDesignFile(models.Model):
    _name = 'vt.design.file'
    _description = 'Design / Manufacturing File'
    _order = 'bom_id, file_type, revision desc'

    bom_id = fields.Many2one('mrp.bom', required=True, ondelete='cascade')
    file_type = fields.Selection([
        ('gerber', 'Gerber'), ('firmware', 'Firmware'), ('bom', 'BOM sheet'),
        ('mfg', 'Manufacturing / assembly drawing'), ('other', 'Other')], required=True, default='gerber')
    revision = fields.Char(default='A')
    name = fields.Char(string='Description', required=True)
    file = fields.Binary(string='File', attachment=True)
    filename = fields.Char()


class MrpBom(models.Model):
    _inherit = 'mrp.bom'

    vt_design_file_ids = fields.One2many('vt.design.file', 'bom_id', string='Design & Manufacturing Files')

    def action_vt_import_excel(self):
        self.ensure_one()
        wiz = self.env['vt.bom.import'].create({'bom_id': self.id})
        return {'type': 'ir.actions.act_window', 'name': 'Import BOM from Excel', 'res_model': 'vt.bom.import',
                'res_id': wiz.id, 'view_mode': 'form', 'target': 'new'}
