import base64
import io

from odoo import fields, models
from odoo.exceptions import UserError


class VtBomImport(models.TransientModel):
    _name = 'vt.bom.import'
    _description = 'Import BOM from Excel'

    bom_id = fields.Many2one('mrp.bom', required=True)
    file = fields.Binary(string='Excel file (.xlsx)')
    filename = fields.Char()
    replace = fields.Boolean(string='Replace existing lines', default=False)
    result = fields.Text(readonly=True)

    def action_download_template(self):
        """Give the user a ready-made Excel sheet in the exact layout the import reads."""
        self.ensure_one()
        import openpyxl
        from openpyxl.styles import Font, PatternFill
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.title = 'BOM'
        sheet.append(['Component Code', 'Component Name (info only)', 'Quantity'])
        for cell in sheet[1]:
            cell.font = Font(bold=True, color='FFFFFF')
            cell.fill = PatternFill('solid', fgColor='1F4E78')
        samples = self.bom_id.bom_line_ids[:5].mapped(lambda l: (l.product_id.default_code, l.product_id.name, l.product_qty))
        if not samples:
            comps = self.env['product.product'].search([('default_code', '!=', False), ('type', '=', 'consu')], limit=3)
            samples = [(c.default_code, c.name, 1) for c in comps] or [('IC-MCU32', '32-bit MCU', 1)]
        for row in samples:
            sheet.append(list(row))
        for col, width in zip('ABC', (22, 40, 12)):
            sheet.column_dimensions[col].width = width
        notes = book.create_sheet('How to fill')
        for line in ('Fill the BOM sheet: one component per row, starting from row 2.',
                     'Component Code must match the product Internal Reference (the name also works).',
                     'Column B is only for your reference - it is ignored on import.',
                     'Quantity is per one unit of the finished product.',
                     'Delete the sample rows before uploading your own list.'):
            notes.append([line])
        notes.column_dimensions['A'].width = 90
        buf = io.BytesIO()
        book.save(buf)
        att = self.env['ir.attachment'].create({
            'name': 'BOM_import_template.xlsx', 'type': 'binary', 'datas': base64.b64encode(buf.getvalue()),
            'res_model': self._name, 'res_id': self.id,
            'mimetype': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})
        return {'type': 'ir.actions.act_url', 'url': '/web/content/%s?download=true' % att.id, 'target': 'self'}

    def action_import(self):
        """Columns (same as the downloadable template): Component Code | Component Name (ignored) | Quantity."""
        self.ensure_one()
        if not self.file:
            raise UserError('Please upload the Excel file first (use Download Sample Template if you need the layout).')
        try:
            import openpyxl
            book = openpyxl.load_workbook(io.BytesIO(base64.b64decode(self.file)), data_only=True)
        except Exception as exc:
            raise UserError('Could not read the file. Please upload an .xlsx sheet. (%s)' % exc)
        rows = list(book.active.iter_rows(values_only=True))
        if len(rows) < 2:
            raise UserError('The sheet has no data rows.')
        Product = self.env['product.product']
        lines, missing = [], []
        header = [str(h or '').strip().lower() for h in rows[0]]
        qty_col = next((i for i, h in enumerate(header) if h.startswith('quantity') or h in ('qty', 'qty.')), 1)
        for row in rows[1:]:
            if not row or not row[0]:
                continue
            try:
                ref, qty = str(row[0]).strip(), float(row[qty_col] or 0)
            except (ValueError, TypeError, IndexError):
                raise UserError('Quantity for "%s" is not a number. Please use the downloaded template.' % row[0])
            product = Product.search(['|', ('default_code', '=', ref), ('name', '=ilike', ref)], limit=1)
            if not product:
                missing.append(ref)
                continue
            lines.append((0, 0, {'product_id': product.id, 'product_qty': qty or 1.0}))
        if self.replace:
            lines = [(5, 0, 0)] + lines
        self.bom_id.write({'bom_line_ids': lines})
        self.bom_id.message_post(body='BOM imported from Excel (%s): %s line(s) added%s.' % (
            self.filename or 'file', len([l for l in lines if l[0] == 0]),
            ', not found: %s' % ', '.join(missing) if missing else ''))
        if missing:
            self.result = 'Imported. These items were not found and were skipped: ' + ', '.join(missing)
            return {'type': 'ir.actions.act_window', 'res_model': 'vt.bom.import', 'res_id': self.id,
                    'view_mode': 'form', 'target': 'new'}
        return {'type': 'ir.actions.act_window', 'res_model': 'mrp.bom', 'res_id': self.bom_id.id,
                'view_mode': 'form', 'target': 'current'}
