from datetime import datetime, time

import pytz
from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.room_booking_report.models.room_booking_report import REPORT_STATES
from odoo.addons.room_booking_report.wizard.room_booking_monthly_wizard import MONTH_NAMES

PERIODS = ('month', 'last_month')
USED_STATES = ('approved', 'done')
TOP_ROOMS = 5
QUEUE_SIZE = 5


class RoomBookingBoard(models.AbstractModel):
    """Penyedia data dashboard. Tidak punya tabel; hanya mengumpulkan angka dari model lain."""
    _name = 'room.booking.board'
    _description = 'Data Dashboard Reservasi Ruangan'

    @api.model
    def _check_allowed(self):
        if not self.env.user.has_group('room_booking.group_room_booking_approver'):
            raise AccessError(_("Dashboard hanya untuk Approver dan Admin Fasilitas."))

    @api.model
    def _period_bounds(self, period):
        """Tanggal awal (lokal), serta batas awal dan akhir periode dalam UTC (akhir eksklusif).
        Batas bulan dihitung menurut zona waktu pengguna."""
        if period not in PERIODS:
            raise UserError(_("Periode tidak dikenal: %s") % period)
        local_now = fields.Datetime.context_timestamp(self, fields.Datetime.now())
        tz = pytz.timezone(local_now.tzinfo.zone)
        first = local_now.date().replace(day=1)
        if period == 'last_month':
            first = first - relativedelta(months=1)
        following = first + relativedelta(months=1)

        def to_utc(day):
            return tz.localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)

        return first, to_utc(first), to_utc(following)

    @api.model
    def _local_label(self, value):
        local = fields.Datetime.context_timestamp(self, value)
        return '%d %s %d, %s' % (local.day, MONTH_NAMES[local.month - 1][:3], local.year, local.strftime('%H:%M'))

    @api.model
    def get_data(self, period='month'):
        """Semua angka dashboard dalam satu panggilan."""
        self._check_allowed()
        first, start, end = self._period_bounds(period)
        Report = self.env['room.booking.report']
        in_period = [('start_datetime', '>=', start), ('start_datetime', '<', end)]

        # Angka "saat ini" memakai ulang rumus Kondisi Hari Ini, supaya tidak ada dua definisi.
        dash = self.env['room.booking.dashboard'].create({})

        counts = {state: int(nbr) for state, nbr in Report._read_group(in_period, ['state'], ['nbr:sum'])}
        done = counts.get('done', 0)
        no_show = counts.get('no_show', 0)

        used = in_period + [('state', 'in', USED_STATES)]
        rooms = [{
            'id': room.id,
            'name': room.name,
            'bookings': int(nbr),
            'hours': round(hours, 1),
        } for room, nbr, hours in Report._read_group(
            used, ['room_id'], ['nbr:sum', 'hours:sum'], order='hours:sum desc', limit=TOP_ROOMS)]
        usages = [value for value in Report.search(used).mapped('capacity_usage') if value]

        pending = self.env['room.booking'].search(
            dash._domain_pending(), order='start_datetime asc, id', limit=QUEUE_SIZE)

        return {
            'period': {
                'key': period,
                'label': '%s %d' % (MONTH_NAMES[first.month - 1], first.year),
            },
            'now': {
                'today': dash.today_count,
                'ongoing': dash.ongoing_count,
                'pending': dash.pending_count,
                'occupancy': dash.occupancy_today,
            },
            'stats': {
                'total': sum(counts.values()),
                'done': done,
                'no_show': no_show,
                'attendance_rate': done / (done + no_show) if (done + no_show) else None,
                'avg_usage': sum(usages) / len(usages) if usages else None,
            },
            'states': [{'state': key, 'label': label, 'count': counts.get(key, 0)} for key, label in REPORT_STATES],
            'rooms': rooms,
            'queue': [{
                'id': booking.id,
                'reference': booking.name,
                'purpose': booking.purpose,
                'room': booking.room_id.name,
                'start_label': self._local_label(booking.start_datetime),
            } for booking in pending],
        }