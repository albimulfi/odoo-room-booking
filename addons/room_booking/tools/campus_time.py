"""Satu sumber zona waktu untuk seluruh sistem: zona waktu kampus.

Jam operasional, batas hari/bulan, pesan error, API, dan email semuanya memakai ini,
bukan zona waktu akun pengguna (yang bisa kosong atau berbeda-beda).
Nilainya dari parameter sistem 'room_booking.timezone'."""
from datetime import datetime, time

import pytz

TZ_PARAM = 'room_booking.timezone'
DEFAULT_TZ = 'Asia/Jakarta'


def tz_name(env):
    name = env['ir.config_parameter'].sudo().get_param(TZ_PARAM) or DEFAULT_TZ
    return name if name in pytz.all_timezones_set else DEFAULT_TZ


def tz(env):
    return pytz.timezone(tz_name(env))


def to_local(env, value):
    """datetime UTC (tanpa zona, format database Odoo) -> datetime berzona waktu kampus."""
    return pytz.utc.localize(value).astimezone(tz(env))


def local_midnight_utc(env, day):
    """Awal hari `day` (date) di zona waktu kampus -> datetime UTC tanpa zona."""
    return tz(env).localize(datetime.combine(day, time.min)).astimezone(pytz.utc).replace(tzinfo=None)