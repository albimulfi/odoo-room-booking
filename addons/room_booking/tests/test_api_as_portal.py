"""Seluruh test API yang sudah ada, diulang dengan pengguna bawaan berstatus portal (mahasiswa tahap 2).
Modulnya diimpor (bukan kelasnya) supaya kelas induk tidak ikut terkumpul dua kali."""
from odoo.tests import tagged

from . import test_api_attendance, test_api_bookings, test_api_calendar, test_api_checkin, test_privacy
from .common_api import PORTAL_GROUP


@tagged('post_install', '-at_install')
class TestBookingsApiAsPortal(test_api_bookings.TestRoomBookingApiBookings):
    api_user_group = PORTAL_GROUP


@tagged('post_install', '-at_install')
class TestAttendanceApiAsPortal(test_api_attendance.TestRoomBookingApiAttendance):
    api_user_group = PORTAL_GROUP


@tagged('post_install', '-at_install')
class TestCalendarApiAsPortal(test_api_calendar.TestRoomBookingApiCalendar):
    api_user_group = PORTAL_GROUP


@tagged('post_install', '-at_install')
class TestCheckinApiAsPortal(test_api_checkin.TestRoomBookingApiCheckin):
    api_user_group = PORTAL_GROUP


@tagged('post_install', '-at_install')
class TestCampusNumberApiAsPortal(test_privacy.TestCampusNumberApi):
    api_user_group = PORTAL_GROUP