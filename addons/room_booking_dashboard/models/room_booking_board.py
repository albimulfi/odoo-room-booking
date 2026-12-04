from datetime import timedelta

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError

from odoo.addons.room_booking.tools import campus_time
from odoo.addons.room_booking.models.room_room import ITEM_ROOM_TYPES, ROOM_TYPES
from odoo.addons.room_booking_report.models.room_booking_report import CAMPUS_ROLES, REPORT_STATES
from odoo.addons.room_booking_report.wizard.room_booking_monthly_wizard import MONTH_NAMES

PERIODS = ('month', 'last_month')
USED_STATES = ('approved', 'done')
TOP_ROOMS = 5
QUEUE_SIZE = 5
TOP_ORGANIZATIONS = 5
TOP_ITEMS = 5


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
        Batas bulan dihitung menurut zona waktu kampus."""
        if period not in PERIODS:
            raise UserError(_("Periode tidak dikenal: %s") % period)
        local_now = campus_time.to_local(self.env, fields.Datetime.now())
        first = local_now.date().replace(day=1)
        if period == 'last_month':
            first = first - relativedelta(months=1)
        following = first + relativedelta(months=1)

        def to_utc(day):
            return campus_time.local_midnight_utc(self.env, day)

        return first, to_utc(first), to_utc(following)

    @api.model
    def _local_label(self, value):
        local = campus_time.to_local(self.env, value)
        return '%d %s %d, %s' % (local.day, MONTH_NAMES[local.month - 1][:3], local.year, local.strftime('%H:%M'))

    @api.model
    def get_data(self, period='month'):
        """Semua angka dashboard dalam satu panggilan."""
        self._check_allowed()
        first, start, end = self._period_bounds(period)
        today = campus_time.to_local(self.env, fields.Datetime.now()).date()
        last_day = first + relativedelta(months=1) - timedelta(days=1)
        if period == 'month':
            last_day = min(last_day, today)  # laporan bulan berjalan hanya sampai hari ini
        Report = self.env['room.booking.report']
        in_period = [('start_datetime', '>=', start), ('start_datetime', '<', end)]

        # Angka "saat ini" memakai ulang rumus Kondisi Hari Ini, supaya tidak ada dua definisi.
        # new(): record virtual di memori, tidak ada baris yang ditulis ke database tiap dashboard dibuka.
        dash = self.env['room.booking.dashboard'].new({})
        # Jam kuliah rutin dihitung terpisah dari booking kegiatan. Bulan berjalan hanya sampai akhir hari ini.
        class_end = min(end, dash._bounds()[2]) if period == 'month' else end
        Room = self.env['room.room']
        all_room_ids = Room.search(Room._space_domain()).ids  # jam kuliah hanya untuk ruangan
        class_hours = self.env['room.class.schedule']._hours_between(all_room_ids, start, class_end)

        counts = {state: int(nbr) for state, nbr in Report._read_group(in_period, ['state'], ['nbr:sum'])}
        done = counts.get('done', 0)
        no_show = counts.get('no_show', 0)

        used = in_period + [('state', 'in', USED_STATES)]
        used_spaces = used + [('room_type', 'not in', ITEM_ROOM_TYPES)]  # jam hanya untuk ruangan
        used_items = used + [('room_type', 'in', ITEM_ROOM_TYPES)]  # barang: jumlah peminjaman
        rooms = [{
            'id': room.id,
            'name': room.name,
            'bookings': int(nbr),
            'hours': round(hours, 1),
        } for room, nbr, hours in Report._read_group(
            used_spaces, ['room_id'], ['nbr:sum', 'hours:sum'], order='hours:sum desc', limit=TOP_ROOMS)]
        usage_rows = Report._read_group(used_spaces + [('capacity_usage', '>', 0)], [], ['capacity_usage:avg'])
        # Tanpa baris yang cocok, Odoo mengembalikan False untuk avg; dashboard memakai None = "belum ada data".
        avg_usage = (usage_rows[0][0] if usage_rows else None) or None

        # Pemakaian per jenis pemohon: tiga jenis tetap tampil walau nol; "Lainnya" hanya bila ada
        by_role = {role or False: (int(nbr), hours) for role, nbr, hours in Report._read_group(
            used_spaces, ['requester_role'], ['nbr:sum', 'hours:sum'])}
        role_rows = list(CAMPUS_ROLES)
        if False in by_role:
            role_rows.append((False, _("Lainnya")))
        requesters = []
        for key, label in role_rows:
            count, hours = by_role.get(key, (0, 0.0))
            requesters.append({
                'key': key or 'other', 'label': label, 'bookings': count, 'hours': round(hours, 1)})

        organizations = [{
            'id': org.id,
            'name': org.name,
            'bookings': int(nbr),
            'hours': round(hours, 1),
        } for org, nbr, hours in Report._read_group(
            used_spaces + [('organization_id', '!=', False)], ['organization_id'], ['nbr:sum', 'hours:sum'],
            order='hours:sum desc', limit=TOP_ORGANIZATIONS)]

        # Peralatan dan kendaraan: dihitung per peminjaman, bukan per jam
        type_labels = dict(ROOM_TYPES)
        item_total = Report._read_group(used_items, [], ['nbr:sum'])[0][0] or 0
        items = [{
            'id': room.id,
            'name': room.name,
            'type': room.room_type,
            'type_label': type_labels.get(room.room_type, ''),
            'loans': int(nbr),
        } for room, nbr in Report._read_group(
            used_items, ['room_id'], ['nbr:sum'], order='nbr:sum desc', limit=TOP_ITEMS)]

        pending = self.env['room.booking'].search(
            dash._domain_pending(), order='start_datetime asc, id', limit=QUEUE_SIZE)

        return {
            'period': {
                'key': period,
                'label': '%s %d' % (MONTH_NAMES[first.month - 1], first.year),
                'date_from': first.isoformat(),
                'date_to': last_day.isoformat(),
            },
            'now': {
                'today': dash.today_count,
                'ongoing': dash.ongoing_count,
                'pending': dash.pending_count,
                'occupancy': dash.occupancy_today,
                'class_occupancy': dash.class_occupancy_today,
                'item_loans': dash.item_loans_today,
            },
            'stats': {
                'total': sum(counts.values()),
                'done': done,
                'no_show': no_show,
                'attendance_rate': done / (done + no_show) if (done + no_show) else None,
                'avg_usage': avg_usage,
                'class_hours': round(class_hours, 1),
                'item_loans': int(item_total),
            },
            'states': [{'state': key, 'label': label, 'count': counts.get(key, 0)} for key, label in REPORT_STATES],
            'rooms': rooms,
            'requesters': requesters,
            'organizations': organizations,
            'items': items,
            'queue': [{
                'id': booking.id,
                'reference': booking.name,
                'purpose': booking.purpose,
                'room': booking.room_id.name,
                'start_label': self._local_label(booking.start_datetime),
            } for booking in pending],
        }