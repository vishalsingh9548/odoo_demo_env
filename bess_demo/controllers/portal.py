import werkzeug

from collections import OrderedDict

from odoo import _, fields, http
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.addons.mrp_subcontracting.controllers.portal import CustomerPortal
from odoo.addons.portal.controllers.portal import pager as portal_pager

VT_PER_PAGE = 10


class VtSubcontractPortal(CustomerPortal):
    """Subcontractor (portal user) ticks the PCB process steps of their own order."""

    @http.route(['/my/productions', '/my/productions/page/<int:page>'], type='http', auth='user', website=True)
    def portal_my_productions(self, page=1, date_begin=None, date_end=None, sortby='date', filterby='all'):
        """Same list as standard, but 10 per page and Open / Late / Done filters (used by the banner tiles)."""
        partner = request.env.user.partner_id.commercial_partner_id
        Picking = request.env['stock.picking']
        domain = [('partner_id.commercial_partner_id', '=', partner.id), ('move_ids.is_subcontract', '=', True)]
        if date_begin and date_end:
            domain += [('create_date', '>', date_begin), ('create_date', '<=', date_end)]
        filters = {
            'all': {'label': _('All'), 'domain': []},
            'open': {'label': _('Open'), 'domain': [('state', 'not in', ('done', 'cancel'))]},
            'late': {'label': _('Late'), 'domain': [('state', 'not in', ('done', 'cancel')),
                                                    ('date_deadline', '<', fields.Datetime.now())]},
            'done': {'label': _('Completed'), 'domain': [('state', '=', 'done')]},
        }
        if filterby not in filters:
            filterby = 'all'
        domain += filters[filterby]['domain']
        sortings = {
            'date': {'label': _('Newest'), 'order': 'create_date desc, id desc'},
            'name': {'label': _('Name'), 'order': 'name asc, id asc'},
        }
        if sortby not in sortings:
            sortby = 'date'
        pager = portal_pager(
            url='/my/productions',
            url_args={'date_begin': date_begin, 'date_end': date_end, 'sortby': sortby, 'filterby': filterby},
            total=Picking.search_count(domain), page=page, step=VT_PER_PAGE)
        pickings = Picking.search(domain, order=sortings[sortby]['order'], limit=VT_PER_PAGE, offset=pager['offset'])
        return request.render('mrp_subcontracting.portal_my_productions', {
            'date': date_begin, 'pickings': pickings, 'page_name': 'production', 'pager': pager,
            'searchbar_sortings': sortings, 'sortby': sortby,
            'searchbar_filters': OrderedDict(filters), 'filterby': filterby,
            'default_url': '/my/productions',
        })

    @http.route('/my/productions/<int:picking_id>/step/<int:step_id>/<string:action>', type='http', auth='user',
                methods=['POST'], csrf=True)
    def vt_step_action(self, picking_id, step_id, action, **kw):
        try:
            picking = self._document_check_access('stock.picking', picking_id)
        except (AccessError, MissingError):
            raise werkzeug.exceptions.NotFound()
        picking = picking.sudo()
        step = request.env['vt.production.step'].sudo().browse(step_id).exists()
        if (not step or action not in ('start', 'done', 'reopen') or step not in picking.vt_step_ids
                or picking.state in ('done', 'cancel')):
            raise werkzeug.exceptions.NotFound()
        step.vt_apply(action, request.env.user.partner_id)
        return request.redirect('/my/productions/%s' % picking_id)
