import json
from datetime import datetime, timedelta
from urllib.parse import urlencode

from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestRoomBookingApiRooms(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.password = 'Rahasia#12345'
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Mahasiswa Ruangan', 'login': 'mhs_rooms@kampus.test', 'password': cls.password,
            'groups_id': [(6, 0, [cls.env.ref('room_booking.group_room_booking_user').id])],
        })
        Room = cls.env['room.room']
        cls.room_a = Room.create({'name': 'API Ruang A', 'code': 'API-A', 'capacity': 10,
                                  'room_type': 'meeting_room', 'opening_hour': 0.0, 'closing_hour': 24.0})
        cls.room_b = Room.create({'name': 'API Aula B', 'code': 'API-B', 'capacity': 30,
                                  'room_type': 'hall', 'opening_hour': 0.0, 'closing_hour': 24.0})
        # 1 Des 2026 pukul 09:00-11:00 WIB = 02:00-04:00 UTC, ruang A terisi
        start = datetime(2026, 12, 1, 2)
        booking = cls.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': cls.room_a.id, 'user_id': cls.user.id, 'purpose': 'Tes API',
            'attendees': 5, 'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': 'approved'})

    def _login(self):
        res = self.url_open(
            '/api/v1/auth/login',
            data=json.dumps({'login': self.user.login, 'password': self.password, 'db': self.env.cr.dbname}),
            headers={'Content-Type': 'application/json'})
        self.assertEqual(res.status_code, 200)

    def _get(self, path, **params):
        url = path + ('?' + urlencode(params) if params else '')
        return self.url_open(url, allow_redirects=False)

    def test_rooms_require_login(self):
        res = self._get('/api/v1/rooms')
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()['error']['code'], 'unauthorized')

    def test_list_filters(self):
        self._login()
        data = self._get('/api/v1/rooms', q='API ').json()['data']
        self.assertEqual({r['code'] for r in data['items']}, {'API-A', 'API-B'})
        data = self._get('/api/v1/rooms', q='API ', min_capacity=20).json()['data']
        self.assertEqual([r['code'] for r in data['items']], ['API-B'])
        data = self._get('/api/v1/rooms', q='API ', room_type='meeting_room').json()['data']
        self.assertEqual([r['code'] for r in data['items']], ['API-A'])
        self.assertEqual(self._get('/api/v1/rooms', room_type='tidak_ada').status_code, 400)

    def test_detail_and_not_found(self):
        self._login()
        res = self._get('/api/v1/rooms/%d' % self.room_a.id)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['data']['opening_time'], '00:00')
        self.assertEqual(self._get('/api/v1/rooms/99999999').status_code, 404)

    def test_available_excludes_booked_room(self):
        self._login()
        # waktu tanpa offset dianggap zona waktu pengguna (Asia/Jakarta)
        res = self._get('/api/v1/rooms/available', start='2026-12-01T09:30', end='2026-12-01T10:30')
        self.assertEqual(res.status_code, 200)
        codes = {r['code'] for r in res.json()['data']['items']}
        self.assertNotIn('API-A', codes)
        self.assertIn('API-B', codes)

    def test_available_after_booking_ends(self):
        self._login()
        res = self._get('/api/v1/rooms/available', start='2026-12-01T11:00', end='2026-12-01T12:00')
        codes = {r['code'] for r in res.json()['data']['items']}
        self.assertIn('API-A', codes)

    def test_available_validation(self):
        self._login()
        self.assertEqual(self._get('/api/v1/rooms/available').status_code, 400)
        res = self._get('/api/v1/rooms/available', start='2026-12-01T12:00', end='2026-12-01T10:00')
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['error']['code'], 'invalid_range')

    def test_slots_hide_requester(self):
        self._login()
        res = self._get('/api/v1/rooms/%d/slots' % self.room_a.id,
                        date_from='2026-12-01', date_to='2026-12-02')
        self.assertEqual(res.status_code, 200)
        items = res.json()['data']['items']
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]['status'], 'approved')
        self.assertEqual(items[0]['start'], '2026-12-01T09:00+07:00')
        self.assertFalse({'user', 'user_id', 'purpose', 'requester'} & set(items[0]))

    def test_pending_requests_are_visible_but_do_not_make_the_room_busy(self):
        start = datetime(2026, 12, 2, 2)   # 2 Des 2026 09:00-11:00 WIB
        booking = self.env['room.booking'].with_context(mail_notrack=True).create({
            'room_id': self.room_b.id, 'user_id': self.user.id, 'purpose': 'Menunggu', 'attendees': 5,
            'start_datetime': start, 'end_datetime': start + timedelta(hours=2)})
        booking.write({'state': 'submitted'})
        self._login()
        res = self._get('/api/v1/rooms/%d/slots' % self.room_b.id, date_from='2026-12-02', date_to='2026-12-03')
        items = res.json()['data']['items']
        self.assertEqual([(i['status'], i['status_label']) for i in items], [('submitted', 'Menunggu persetujuan')])
        res = self._get('/api/v1/rooms/available', start='2026-12-02T09:30', end='2026-12-02T10:30')
        self.assertIn('API-B', {r['code'] for r in res.json()['data']['items']})

    def test_slots_include_class_schedule_as_separate_blocks(self):
        # 1 Des 2026 adalah hari Selasa; kuliah 13:00-15:00 WIB berlaku sampai 15 Des
        self.env['room.class.schedule'].create({
            'name': 'Algoritma', 'room_id': self.room_a.id, 'weekday': '1',
            'start_time': 13.0, 'end_time': 15.0,
            'date_from': datetime(2026, 12, 1).date(), 'date_to': datetime(2026, 12, 15).date()})
        self._login()
        res = self._get('/api/v1/rooms/%d/slots' % self.room_a.id, date_from='2026-12-01', date_to='2026-12-09')
        self.assertEqual(res.status_code, 200)
        items = res.json()['data']['items']
        self.assertEqual([item['status'] for item in items], ['approved', 'class', 'class'])
        self.assertEqual(items[1]['start'], '2026-12-01T13:00+07:00')
        self.assertEqual(items[2]['start'], '2026-12-08T13:00+07:00')
        self.assertEqual((items[1]['status_label'], items[1]['title']), ('Jadwal kuliah', 'Algoritma'))

    def test_available_filters_by_facility(self):
        Tag = self.env['room.facility.tag']
        ac, wifi = Tag.create({'name': 'AC Uji'}), Tag.create({'name': 'Wifi Uji'})
        self.room_a.facility_tag_ids = ac
        self._login()

        def ids(**extra):
            res = self._get('/api/v1/rooms/available', start='2026-12-02T09:00', end='2026-12-02T10:00', **extra)
            self.assertEqual(res.status_code, 200, res.text)
            return [item['id'] for item in res.json()['data']['items']]

        self.assertIn(self.room_a.id, ids(facility_ids=str(ac.id)))
        self.assertNotIn(self.room_b.id, ids(facility_ids=str(ac.id)))                # tidak punya AC
        self.assertNotIn(self.room_a.id, ids(facility_ids='%d,%d' % (ac.id, wifi.id)))  # semua fasilitas harus dimiliki
        self.assertIn(self.room_b.id, ids())                                           # tanpa filter: semua ruangan