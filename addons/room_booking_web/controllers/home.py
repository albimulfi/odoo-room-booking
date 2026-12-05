from odoo import http
from odoo.http import request

from odoo.addons.web.controllers.home import Home

WEB_APP = '/booking'


def _is_external(uid):
    """Akun portal (share): tidak punya backend, hanya memakai web RuangIn."""
    return bool(uid) and bool(request.env['res.users'].sudo().browse(uid).share)


class RoomBookingHome(Home):
    """Mahasiswa portal diarahkan ke web RuangIn, bukan ke halaman "You are logged in" bawaan Odoo."""

    @http.route()
    def index(self, *args, **kw):
        if _is_external(request.session.uid):
            return request.redirect(WEB_APP, 303)
        return super().index(*args, **kw)

    @http.route()
    def web_client(self, *args, **kw):
        if _is_external(request.session.uid):
            return request.redirect(WEB_APP, 303)
        return super().web_client(*args, **kw)

    def _login_redirect(self, uid, redirect=None):
        if not redirect and _is_external(uid):
            return WEB_APP
        return super()._login_redirect(uid, redirect=redirect)