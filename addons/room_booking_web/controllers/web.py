import os

from odoo import http
from odoo.http import request
from odoo.tools import config

STATIC_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'static', 'web')

# Versi aset dihitung sekali per proses server (restart server setelah memperbarui modul).
_version_cache = []


def _dev_mode():
    return bool(config.get('dev_mode'))


def _asset_version():
    """Penanda versi berkas statis, supaya browser tidak memakai JS/CSS lama dari cache.
    Normalnya dihitung sekali; pada mode dev dihitung ulang tiap permintaan agar editan langsung terlihat."""
    if _version_cache and not _dev_mode():
        return _version_cache[0]
    mtimes = [os.path.getmtime(os.path.join(STATIC_DIR, name)) for name in os.listdir(STATIC_DIR)]
    version = str(int(max(mtimes))) if mtimes else '0'
    _version_cache[:] = [version]
    return version


class RoomBookingWeb(http.Controller):

    @http.route(['/booking', '/booking/'], type='http', auth='public', methods=['GET'])
    def web_app(self):
        with open(os.path.join(STATIC_DIR, 'index.html'), encoding='utf-8') as handle:
            html = handle.read().replace('{{VERSION}}', _asset_version())
        return request.make_response(html, headers=[
            ('Content-Type', 'text/html; charset=utf-8'),
            ('Cache-Control', 'no-cache'),
        ])