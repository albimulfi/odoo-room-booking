from datetime import timedelta

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

from odoo.addons.room_booking.models.room_booking import PURPOSE_TYPES
from ..models.room_booking_report import WEEKDAYS
from odoo.addons.room_booking.tools import campus_time
from odoo.addons.room_booking.models.room_room import ITEM_ROOM_TYPES, ROOM_TYPES

MONTH_NAMES = [
    'Januari', 'Februari', 'Maret', 'April', 'Mei', 'Juni',
    'Juli', 'Agustus', 'September', 'Oktober', 'November', 'Desember',
]
CAPACITY_LOW = 0.4       # di bawah ini ruangan dianggap terlalu besar
CAPACITY_HIGH = 0.9      # di atas ini ruangan dianggap hampir penuh
MIN_SAMPLE = 3           # minimal booking agar kesimpulan kapasitas dianggap cukup data
MAX_DAYS = 366
USED_STATES = ('approved', 'done')                 # ruangan benar-benar dipakai
GRANTED_STATES = ('approved', 'done', 'no_show')   # booking yang sempat disetujui

def fmt_pct(value):
    return '-' if value is None else '%d%%' % round(value * 100)


def fmt_num(value, digits=1):
    return ('%.*f' % (digits, value)).replace('.', ',')


def fmt_date(day):
    return '%d %s %d' % (day.day, MONTH_NAMES[day.month - 1], day.year)


class RoomBookingMonthlyWizard(models.TransientModel):
    _name = 'room.booking.monthly.wizard'
    _description = 'Wizard Laporan Penggunaan Ruangan'

    date_from = fields.Date(string='Dari Tanggal', required=True, default=lambda self: self._default_date_from())
    date_to = fields.Date(string='Sampai Tanggal', required=True, default=lambda self: self._default_date_to())

    @api.model
    def _default_date_from(self):
        """Hari pertama bulan lalu."""
        first_of_month = fields.Date.context_today(self).replace(day=1)
        return (first_of_month - timedelta(days=1)).replace(day=1)

    @api.model
    def _default_date_to(self):
        """Hari terakhir bulan lalu."""
        return fields.Date.context_today(self).replace(day=1) - timedelta(days=1)

    @api.constrains('date_from', 'date_to')
    def _check_period(self):
        for wiz in self:
            if wiz.date_to < wiz.date_from:
                raise ValidationError(_("Tanggal akhir tidak boleh sebelum tanggal awal."))
            if (wiz.date_to - wiz.date_from).days > MAX_DAYS:
                raise ValidationError(_("Periode laporan maksimal %s hari.") % MAX_DAYS)

    def action_print(self):
        self.ensure_one()
        # config=False: template ini tidak memakai layout dokumen perusahaan, jadi lewati dialog pengaturannya
        return self.env.ref('room_booking_report.action_report_monthly').report_action(self, config=False)

    # ------------------------------------------------------------------
    # Pengumpulan data laporan
    # ------------------------------------------------------------------
    def _utc_bounds(self):
        """Batas periode (UTC) berdasarkan tanggal yang dipilih dalam zona waktu kampus."""
        self.ensure_one()
        return (campus_time.local_midnight_utc(self.env, self.date_from),
                campus_time.local_midnight_utc(self.env, self.date_to + timedelta(days=1)))

    @staticmethod
    def _capacity_verdict(usage, bookings):
        if usage is None or bookings < MIN_SAMPLE:
            return _('Data belum cukup')
        if usage < CAPACITY_LOW:
            return _('Terlalu besar untuk kebutuhan nyata')
        if usage > CAPACITY_HIGH:
            return _('Hampir penuh, pertimbangkan ruangan lebih besar')
        return _('Ukuran sesuai')

    def _get_report_data(self):
        self.ensure_one()
        Report = self.env['room.booking.report']
        start, end = self._utc_bounds()
        base = [('start_datetime', '>=', start), ('start_datetime', '<', end)]
        used = base + [('state', 'in', USED_STATES)]
        used_spaces = used + [('room_type', 'not in', ITEM_ROOM_TYPES)]   # jam hanya untuk ruangan
        used_items = used + [('room_type', 'in', ITEM_ROOM_TYPES)]        # peralatan dan kendaraan: per peminjaman
        granted = base + [('state', 'in', GRANTED_STATES)]
        done_base = base + [('state', '=', 'done')]

        # 1) Ringkasan
        by_state = dict(Report._read_group(base, ['state'], ['nbr:sum']))
        done = by_state.get('done', 0)
        no_show = by_state.get('no_show', 0)
        used_hours = Report._read_group(used_spaces, [], ['hours:sum'])[0][0] or 0.0
        Room = self.env['room.room']
        spaces = Room.search(Room._space_domain())
        # Jam kuliah per ruangan; totalnya dipakai di ringkasan.
        class_hours_by_room = {
            room.id: self.env['room.class.schedule']._hours_between([room.id], start, end) for room in spaces}
        class_hours = sum(class_hours_by_room.values())

        # 2) Per ruangan
        attendance_by_room = {
            room.id: rate for room, rate in Report._read_group(
                base + [('state', 'in', ('done', 'no_show'))], ['room_id'], ['attendance_rate:avg'])}
        done_base = base + [('state', '=', 'done')]
        present_by_room = {
            room.id: avg for room, avg in Report._read_group(
                done_base, ['room_id'], ['present_count:avg'])}
        room_types = dict(ROOM_TYPES)
        rooms, listed_ids = [], set()
        for room, bookings, hours, attendees, usage in Report._read_group(
                used_spaces, ['room_id'], ['nbr:sum', 'hours:sum', 'attendees:avg', 'capacity_usage:avg'],
                order='nbr:sum desc'):
            listed_ids.add(room.id)
            rooms.append({
                'name': room.name,
                'type': room_types.get(room.room_type, ''),
                'capacity': room.capacity,
                'bookings': bookings,
                'hours': fmt_num(hours or 0.0),
                'class_hours': fmt_num(class_hours_by_room.get(room.id, 0.0)),
                'avg_registered': fmt_num(attendees or 0.0),
                'avg_present': fmt_num(present_by_room[room.id]) if room.id in present_by_room else '-',
                'usage': fmt_pct(usage),
                'attendance': fmt_pct(attendance_by_room.get(room.id)),
                'verdict': self._capacity_verdict(usage, bookings),
            })
        # Ruangan yang hanya dipakai kuliah rutin tetap tampil (jam kuliah terbanyak di depan).
        for room in spaces.sorted(lambda r: (-class_hours_by_room[r.id], r.name)):
            if room.id in listed_ids or not class_hours_by_room[room.id]:
                continue
            listed_ids.add(room.id)
            rooms.append({
                'name': room.name,
                'type': room_types.get(room.room_type, ''),
                'capacity': room.capacity,
                'bookings': 0,
                'hours': fmt_num(0.0),
                'class_hours': fmt_num(class_hours_by_room[room.id]),
                'avg_registered': '-',
                'avg_present': '-',
                'usage': '-',
                'attendance': '-',
                'verdict': _('Hanya dipakai kuliah rutin'),
            })
        unused_rooms = spaces.filtered(lambda r: r.id not in listed_ids).mapped('name')

        # Peralatan dan kendaraan: jumlah peminjaman, bukan jam.
        items, loaned_ids = [], set()
        for room, loans in Report._read_group(used_items, ['room_id'], ['nbr:sum'], order='nbr:sum desc'):
            loaned_ids.add(room.id)
            items.append({'name': room.name, 'type': room_types.get(room.room_type, ''), 'loans': int(loans)})
        unused_items = Room.search(Room._item_domain()).filtered(lambda r: r.id not in loaned_ids).mapped('name')

        # 3) Organisasi / unit teratas
        organizations = [
            {'name': org.name if org else _('Tanpa organisasi / unit'), 'bookings': bookings}
            for org, bookings in Report._read_group(
                granted, ['organization_id'], ['nbr:sum'], order='nbr:sum desc', limit=5)]

        # 4) Kategori keperluan
        purpose_labels = dict(PURPOSE_TYPES)
        purposes = [
            {'name': purpose_labels.get(purpose, purpose), 'bookings': bookings}
            for purpose, bookings in Report._read_group(
                granted, ['purpose_type'], ['nbr:sum'], order='nbr:sum desc')]

        # 5) Jam tersibuk
        weekday_labels = dict(WEEKDAYS)
        peak = [
            {'label': '%s %s' % (weekday_labels.get(weekday, weekday), hour_slot), 'bookings': bookings}
            for weekday, hour_slot, bookings in Report._read_group(
                used_spaces, ['weekday', 'hour_slot'], ['nbr:sum'], order='nbr:sum desc', limit=3)]

        return {
            'period_label': '%s - %s' % (fmt_date(self.date_from), fmt_date(self.date_to)),
            'total': sum(by_state.values()),
            'approved_total': by_state.get('approved', 0) + done + no_show,
            'pending': by_state.get('submitted', 0),
            'rejected': by_state.get('rejected', 0),
            'cancelled': by_state.get('cancelled', 0),
            'done': done,
            'no_show': no_show,
            'attendance_rate': fmt_pct(done / (done + no_show)) if (done + no_show) else '-',
            'used_hours': fmt_num(used_hours),
            'class_hours': fmt_num(class_hours),
            'rooms': rooms,
            'items': items,
            'unused_items': unused_items,
            'item_total': sum(item['loans'] for item in items),
            'unused_rooms': unused_rooms,
            'organizations': organizations,
            'purposes': purposes,
            'peak': peak,
            'low_threshold': fmt_pct(CAPACITY_LOW),
            'high_threshold': fmt_pct(CAPACITY_HIGH),
            'min_sample': MIN_SAMPLE,
        }
