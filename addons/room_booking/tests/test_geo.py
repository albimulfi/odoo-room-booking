from datetime import datetime

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from ..tools import geo

START = datetime(2026, 12, 10, 8, 0)
END = datetime(2026, 12, 10, 10, 0)
LAT, LON = -6.3100, 106.7950


@tagged('post_install', '-at_install')
class TestGeoDistance(TransactionCase):

    def test_same_point_is_zero(self):
        self.assertEqual(geo.distance_m(LAT, LON, LAT, LON), 0)

    def test_one_degree_of_latitude_is_about_111_km(self):
        self.assertAlmostEqual(geo.distance_m(0, 0, 1, 0), 111195, delta=100)

    def test_small_offset_and_symmetry(self):
        there = geo.distance_m(LAT, LON, LAT + 0.001, LON)
        back = geo.distance_m(LAT + 0.001, LON, LAT, LON)
        self.assertAlmostEqual(there, 111.2, delta=1)
        self.assertAlmostEqual(there, back, places=6)


@tagged('post_install', '-at_install')
class TestCheckinLocation(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz='UTC', mail_notrack=True))
        Users = cls.env['res.users'].with_context(no_reset_password=True)
        group = cls.env.ref('room_booking.group_room_booking_user')
        cls.owner = Users.create({
            'name': 'Pemohon Geo', 'login': 'geo_owner@kampus.test', 'email': 'geo_owner@kampus.test',
            'groups_id': [(6, 0, [group.id])]})
        cls.guest = Users.create({
            'name': 'Peserta Geo', 'login': 'geo_guest@kampus.test', 'email': 'geo_guest@kampus.test',
            'room_campus_number': '9025001', 'groups_id': [(6, 0, [group.id])]})
        cls.room = cls.env['room.room'].create({
            'name': 'Ruang Geo', 'code': 'GEO-1', 'capacity': 5,
            'opening_hour': 0.0, 'closing_hour': 24.0,
            'checkin_geo_required': True, 'latitude': LAT, 'longitude': LON, 'geo_radius': 100})
        cls.booking = cls.env['room.booking'].create({
            'room_id': cls.room.id, 'user_id': cls.owner.id, 'purpose': 'Tes lokasi',
            'attendees': 3, 'start_datetime': START, 'end_datetime': END})
        cls.booking.write({'state': 'approved'})

    def _scan(self, lat_offset=0.0, accuracy=10.0):
        location = {'latitude': LAT + lat_offset, 'longitude': LON, 'accuracy': accuracy}
        return self.booking._register_qr_attendee(self.guest, now=START, location=location)

    def test_coordinates_are_required_when_geo_is_on(self):
        with self.assertRaises(ValidationError):
            self.env['room.room'].create({
                'name': 'Tanpa Titik', 'code': 'GEO-2', 'capacity': 2, 'checkin_geo_required': True})

    def test_radius_must_be_reasonable(self):
        for radius in (5, 5000):
            with self.subTest(radius=radius), self.assertRaises(ValidationError):
                self.room.write({'geo_radius': radius})

    def test_geo_off_ignores_location(self):
        self.room.write({'checkin_geo_required': False})
        attendee, already = self.booking._register_qr_attendee(self.guest, now=START)
        self.assertFalse(already)
        self.assertEqual(attendee.identifier, '9025001')

    def test_missing_location_is_rejected_when_required(self):
        with self.assertRaisesRegex(ValidationError, 'lokasi'):
            self.booking._register_qr_attendee(self.guest, now=START)
        self.assertEqual(self.booking.attendee_count, 0)

    def test_inside_radius_is_accepted(self):
        attendee, already = self._scan(lat_offset=0.0005, accuracy=20.0)   # sekitar 55 m
        self.assertFalse(already)
        self.assertEqual(attendee.source, 'qr')

    def test_outside_radius_is_rejected(self):
        with self.assertRaisesRegex(ValidationError, 'radius'):
            self._scan(lat_offset=0.002)   # sekitar 222 m
        self.assertEqual(self.booking.attendee_count, 0)

    def test_inaccurate_location_is_rejected(self):
        with self.assertRaisesRegex(ValidationError, 'akurat'):
            self._scan(accuracy=500.0)   # batas: 2 x radius = 200 m
        self.assertEqual(self.booking.attendee_count, 0)

    def test_already_recorded_does_not_need_location_again(self):
        first, _already = self._scan()
        again, already = self.booking._register_qr_attendee(self.guest, now=START)
        self.assertTrue(already)
        self.assertEqual(again, first)

    def test_coordinates_are_never_stored_on_the_attendee(self):
        fields_ = self.env['room.booking.attendee']._fields
        self.assertNotIn('latitude', fields_)
        self.assertNotIn('longitude', fields_)