from odoo import http

from .api_base import api_endpoint, json_ok

API_VERSION = '1'
API_PREFIX = '/api/v1'


class RoomBookingApi(http.Controller):

    @http.route(API_PREFIX + '/ping', type='http', auth='public', methods=['GET'], csrf=False)
    @api_endpoint(login_required=False)
    def ping(self):
        return json_ok({'status': 'ok', 'api_version': API_VERSION})