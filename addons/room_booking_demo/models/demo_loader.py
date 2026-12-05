import random
from datetime import datetime, time, timedelta

import pytz

from odoo import _, api, fields, models
from odoo.exceptions import UserError

TZ = pytz.timezone('Asia/Jakarta')
PASSWORD = 'Demo#12345'               # bawaan khusus database demo; bisa diganti lewat parameter sistem
ALLOW_PARAM = 'room_booking_demo.allow'
PASSWORD_PARAM = 'room_booking_demo.password'
SEED = 2026
PAST_DAYS = 45
FUTURE_DAYS = 10
FILL_RATE = 0.28                      # peluang sebuah slot terisi booking
SLOTS = [(8, 10), (10, 12), (13, 15), (15, 17)]
MAX_LISTED_ATTENDEES = 12

TAGS = ['Proyektor', 'AC', 'Wi-Fi', 'Papan Tulis', 'Sound System', 'Komputer']

# kunci, nama, NIP
PICS = [
    ('dekan', 'Dr. Sari Wulandari (Dekan FIK)', '198001012005012001'),
    ('kalab', 'Budi Hartono, M.Kom (Kepala Lab)', '198505052010011002'),
    ('akademik', 'Rina Marlina (Staf Akademik)', '199002022015012003'),
]
LECTURERS = [
    ('dosen1', 'Dr. Gunawan, M.T.', '197803032003121001'),
    ('dosen2', 'Hesti Rahayu, M.Kom', '198204042008012002'),
]
STUDENTS = [
    ('mhs1', 'Adit Pratama', '2210511001'),
    ('mhs2', 'Bella Safitri', '2210511002'),
    ('mhs3', 'Cahya Nugraha', '2210511003'),
    ('mhs4', 'Dina Maharani', '2310511004'),
    ('mhs5', 'Eko Prasetyo', '2310511005'),
    ('mhs6', 'Fitri Handayani', '2310511006'),
]
ORGS = [
    ('BEM FIK', 'student_org'),
    ('HIMA Informatika', 'student_org'),
    ('HIMA Sistem Informasi', 'student_org'),
    ('UKM Robotika', 'student_org'),
    ('Program Studi Informatika', 'study_program'),
    ('Fakultas Ilmu Komputer', 'faculty'),
]
# kode, nama, tipe, kapasitas, jam buka, jam tutup, pengelola, fasilitas
ROOMS = [
    ('AULA-01', 'Aula Utama FIK', 'hall', 200, 7, 21, 'dekan', ['Proyektor', 'Sound System', 'AC', 'Wi-Fi']),
    ('RPT-01', 'Ruang Rapat Dekanat', 'meeting_room', 20, 8, 17, 'dekan', ['Proyektor', 'AC', 'Wi-Fi']),
    ('SEM-01', 'Ruang Seminar 1', 'seminar_room', 60, 8, 17, 'akademik', ['Proyektor', 'AC', 'Papan Tulis']),
    ('KLS-A1', 'Ruang Kelas A1', 'classroom', 40, 7, 17, 'akademik', ['Proyektor', 'Papan Tulis', 'AC']),
    ('KLS-A2', 'Ruang Kelas A2', 'classroom', 40, 7, 17, 'akademik', ['Proyektor', 'Papan Tulis']),
    ('LAB-01', 'Laboratorium Komputer 1', 'laboratory', 30, 8, 17, 'kalab',
     ['Komputer', 'AC', 'Proyektor', 'Wi-Fi']),
    ('LAB-02', 'Laboratorium Komputer 2', 'laboratory', 30, 8, 17, 'kalab', ['Komputer', 'AC', 'Wi-Fi']),
    ('RPT-02', 'Ruang Diskusi Mahasiswa', 'meeting_room', 12, 8, 17, 'akademik', ['Papan Tulis', 'Wi-Fi']),
]
PURPOSES = {
    'hall': [('Seminar Nasional', 'seminar'), ('Pelatihan Kepemimpinan', 'student_activity'),
             ('Wisuda Program Studi', 'other')],
    'meeting_room': [('Rapat Koordinasi', 'meeting'), ('Rapat Himpunan', 'student_activity')],
    'seminar_room': [('Sidang Skripsi', 'exam'), ('Workshop UI/UX', 'seminar'), ('Rapat Kerja', 'meeting')],
    'classroom': [('Kuliah Pengganti', 'lecture'), ('Ujian Tengah Semester', 'exam'),
                  ('Belajar Kelompok', 'student_activity')],
    'laboratory': [('Praktikum Basis Data', 'lecture'), ('Pelatihan Pemrograman', 'seminar'),
                   ('Ujian Praktik', 'exam')],
}
REJECT_REASONS = [
    'Ruangan dipakai untuk kegiatan fakultas pada waktu tersebut.',
    'Kegiatan belum melampirkan izin dari dosen pembina.',
]
FIRST_NAMES = ['Agus', 'Bayu', 'Citra', 'Dewi', 'Eka', 'Farhan', 'Gita', 'Hadi', 'Indah', 'Joko', 'Kiki',
               'Lina', 'Maya', 'Nanda', 'Okta', 'Putri', 'Rangga', 'Sinta', 'Tono', 'Umar', 'Vina', 'Yoga']
LAST_NAMES = ['Saputra', 'Wijaya', 'Lestari', 'Kurniawan', 'Permata', 'Hidayat', 'Utami', 'Firmansyah',
              'Ramadhan', 'Anggraini']


def _login(key):
    return 'demo_%s@kampus.demo' % key


class RoomBookingDemo(models.AbstractModel):
    """Memuat data contoh: ruangan, akun, dan riwayat booking beberapa minggu.
    Tanggalnya relatif terhadap hari ini, jadi dashboard dan laporan selalu terisi."""
    _name = 'room.booking.demo'
    _description = 'Pemuat Data Demo Reservasi Ruangan'

    @api.model
    def _db_has_demo_data(self):
        """True bila database ini dibuat dengan data demo Odoo (jadi bukan database produksi)."""
        return bool(self.env['ir.module.module'].sudo().search([('name', '=', 'base')], limit=1).demo)

    @api.model
    def _check_allowed(self):
        """Modul ini membuat akun contoh (termasuk Approver) dengan password yang sama, jadi tidak boleh
        ada di database produksi."""
        opt_in = (self.env['ir.config_parameter'].sudo().get_param(ALLOW_PARAM) or '').strip().lower()
        if opt_in not in ('1', 'true', 'yes') and not self._db_has_demo_data():
            raise UserError(_(
                "Modul data demo menolak dipasang: modul ini membuat akun contoh (termasuk Approver) dengan "
                "password yang sama, jadi tidak boleh ada di database produksi. Pasang hanya di database yang "
                "dibuat dengan data demo, atau isi parameter sistem 'room_booking_demo.allow' dengan 1 bila "
                "Anda yakin ini database demo."))

    @api.model
    def _password(self):
        return self.env['ir.config_parameter'].sudo().get_param(PASSWORD_PARAM) or PASSWORD

    @api.model
    def load(self):
        """Muat data demo. Mengembalikan False bila data demo sudah pernah dimuat."""
        if self.env['res.users'].sudo().search_count([('login', '=', _login('mhs1'))]):
            return False
        self._check_allowed()
        self = self.with_context(
            tz='Asia/Jakarta', mail_notrack=True, no_reset_password=True,
            mail_create_nolog=True, mail_create_nosubscribe=True)
        people = self._create_people()
        rooms = self._create_rooms(people['pics'])
        orgs = self._create_organizations()
        self._create_history(rooms, people, orgs)
        return True

    # ------------------------------------------------------------------
    # Master data
    # ------------------------------------------------------------------
    def _create_people(self):
        Users = self.env['res.users']
        password = self._password()
        user_group = self.env.ref('room_booking.group_room_booking_user')
        approver_group = self.env.ref('room_booking.group_room_booking_approver')
        portal_group = self.env.ref('room_booking.group_room_booking_portal')

        def make(key, name, role, number, group):
            return Users.create({
                'name': name, 'login': _login(key), 'email': _login(key), 'password': password,
                'room_campus_role': role, 'room_campus_number': number,
                'groups_id': [(6, 0, [group.id])]})

        return {
            'pics': {key: make(key, name, 'staff', number, approver_group) for key, name, number in PICS},
            'lecturers': [make(key, name, 'lecturer', number, user_group) for key, name, number in LECTURERS],
            'students': [make(key, name, 'student', number, portal_group) for key, name, number in STUDENTS],
        }

    def _create_rooms(self, pics):
        Tag = self.env['room.facility.tag']
        Room = self.env['room.room']
        tags = {name: Tag.search([('name', '=', name)], limit=1) or Tag.create({'name': name}) for name in TAGS}
        rooms = Room
        for code, name, room_type, capacity, opening, closing, pic, facilities in ROOMS:
            room = Room.search([('code', '=', code)], limit=1) or Room.create({
                'code': code, 'name': name, 'room_type': room_type, 'capacity': capacity,
                'opening_hour': opening, 'closing_hour': closing,
                'manager_ids': [(6, 0, [pics[pic].id])],
                'facility_tag_ids': [(6, 0, [tags[tag].id for tag in facilities])]})
            rooms |= room
        return rooms

    def _create_organizations(self):
        Org = self.env['room.organization']
        orgs = Org
        for name, org_type in ORGS:
            orgs |= Org.search([('name', '=', name)], limit=1) or Org.create({'name': name, 'org_type': org_type})
        return orgs

    # ------------------------------------------------------------------
    # Riwayat booking
    # ------------------------------------------------------------------
    @staticmethod
    def _utc(day, hour):
        """Tanggal lokal (WIB) dan jam bulat -> datetime UTC tanpa zona (format database Odoo)."""
        return TZ.localize(datetime.combine(day, time(hour))).astimezone(pytz.utc).replace(tzinfo=None)

    @staticmethod
    def _pick_state(rnd, start, end, now):
        if end < now:
            roll = rnd.random()
            if roll < 0.72:
                return 'done'
            if roll < 0.82:
                return 'no_show'
            return 'cancelled' if roll < 0.90 else 'rejected'
        if start <= now:
            return 'ongoing'
        roll = rnd.random()
        if roll < 0.50:
            return 'approved'
        return 'submitted' if roll < 0.88 else 'cancelled'

    def _create_history(self, rooms, people, orgs):
        rnd = random.Random(SEED)
        Booking = self.env['room.booking']
        now = fields.Datetime.now()
        today = fields.Date.context_today(self)
        student_orgs = orgs.filtered(lambda o: o.org_type == 'student_org')
        unit_orgs = orgs - student_orgs

        for offset in range(-PAST_DAYS, FUTURE_DAYS + 1):
            day = today + timedelta(days=offset)
            if day.weekday() >= 5:      # Sabtu dan Minggu libur
                continue
            for room in rooms:
                for start_hour, end_hour in SLOTS:
                    if rnd.random() > FILL_RATE:
                        continue
                    if rnd.random() < 0.65:
                        user = rnd.choice(people['students'])
                        org = rnd.choice(student_orgs) if rnd.random() < 0.7 else Booking.env['room.organization']
                    else:
                        user = rnd.choice(people['lecturers'])
                        org = rnd.choice(unit_orgs)
                    title, purpose_type = rnd.choice(PURPOSES[room.room_type])
                    start, end = self._utc(day, start_hour), self._utc(day, end_hour)
                    booking = Booking.create({
                        'room_id': room.id, 'user_id': user.id, 'purpose': title,
                        'purpose_type': purpose_type, 'organization_id': org.id or False,
                        'attendees': rnd.randint(max(2, room.capacity // 4), max(3, room.capacity * 3 // 4)),
                        'start_datetime': start, 'end_datetime': end})
                    state = self._pick_state(rnd, start, end, now)
                    self._apply_state(booking, state, rnd, now)

    def _apply_state(self, booking, state, rnd, now):
        pic = booking.room_id.manager_ids[:1]
        start = booking.start_datetime
        if state == 'done':
            booking.write({'state': 'done', 'approver_id': pic.id,
                           'check_in_datetime': start + timedelta(minutes=rnd.randint(0, 10))})
            self._record_attendance(booking, rnd, now)
        elif state == 'ongoing':
            booking.write({'state': 'approved', 'approver_id': pic.id, 'check_in_datetime': start})
            booking._ensure_checkin_token()
            self._record_attendance(booking, rnd, now)
        elif state == 'approved':
            booking.write({'state': 'approved', 'approver_id': pic.id})
            booking._ensure_checkin_token()
        elif state == 'no_show':
            booking.write({'state': 'no_show', 'approver_id': pic.id})
        elif state == 'rejected':
            booking.write({'state': 'rejected', 'approver_id': pic.id,
                           'reject_reason': rnd.choice(REJECT_REASONS)})
        elif state == 'submitted':
            booking.write({'state': 'submitted',
                           'submitted_datetime': now - timedelta(hours=rnd.randint(1, 20))})
        else:
            booking.write({'state': 'cancelled'})

    def _record_attendance(self, booking, rnd, now):
        present = min(MAX_LISTED_ATTENDEES, max(1, int(booking.attendees * rnd.uniform(0.6, 1.0))))
        base = rnd.randint(0, 9000) * 1000
        self.env['room.booking.attendee'].create([{
            'booking_id': booking.id,
            'name': '%s %s' % (rnd.choice(FIRST_NAMES), rnd.choice(LAST_NAMES)),
            'identifier': '23%08d' % (base + index),
            'source': 'qr' if rnd.random() < 0.65 else 'manual',
            'checkin_datetime': min(now, booking.start_datetime + timedelta(minutes=rnd.randint(-10, 25))),
        } for index in range(present)])