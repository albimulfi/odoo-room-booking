import os

from odoo import http
from odoo.http import request
from odoo.modules.module import get_resource_path


def _asset_version():
    """Penanda versi berkas statis: berubah otomatis tiap berkas diedit,
    sehingga browser tidak memakai JS/CSS lama dari cache."""
    base = get_resource_path('room_booking_web', 'static', 'web')
    mtimes = [os.path.getmtime(os.path.join(base, name)) for name in os.listdir(base)]
    return str(int(max(mtimes))) if mtimes else '0'


class RoomBookingWeb(http.Controller):

    @http.route(['/booking', '/booking/'], type='http', auth='public', methods=['GET'])
    def web_app(self):
        path = get_resource_path('room_booking_web', 'static', 'web', 'index.html')
        with open(path, encoding='utf-8') as handle:
            html = handle.read().replace('{{VERSION}}', _asset_version())
        return request.make_response(html, headers=[
            ('Content-Type', 'text/html; charset=utf-8'),
            ('Cache-Control', 'no-cache'),
        ])