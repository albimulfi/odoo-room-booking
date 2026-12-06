{
    'name': 'Reservasi Ruangan & Fasilitas',
    'version': '17.0.5.0.0',
    'category': 'Services',
    'summary': 'Reservasi ruangan dan fasilitas kampus: persetujuan, jadwal kuliah, check-in QR, dan REST API',
    'description': """
Modul reservasi ruangan dan fasilitas kampus:

- Master ruangan/fasilitas beserta kapasitas dan jam operasional
- Booking dengan kalender, persetujuan, dan deteksi bentrok jadwal (hanya booking Disetujui yang mengunci slot)
- Jadwal kuliah rutin per semester, termasuk impor CSV
- Check-in peserta dengan QR yang berganti tiap menit dan GPS opsional per ruangan
- REST API `/api/v1` yang dipakai aplikasi web mahasiswa di `/booking`
- Hak akses berbasis peran: Pengguna, Approver, Admin Fasilitas, dan Mahasiswa (portal)
    """,
    'author': 'Albi Mulfi',
    'website': 'https://github.com/albimulfi/odoo-room-booking',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/room_booking_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/config_parameter_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron_data.xml',
        'views/room_room_views.xml',
        'views/room_organization_views.xml',
        'views/room_class_schedule_views.xml',
        'views/room_class_schedule_import_views.xml',
        'views/res_users_views.xml',
        'views/room_booking_views.xml',
        'views/room_booking_slot_views.xml',
        'views/room_booking_dashboard_views.xml',
        'views/booking_reject_wizard_views.xml',
        'views/room_availability_wizard_views.xml',
        'views/menu_views.xml',
    ],
    'demo': [],
    'application': True,
    'installable': True,
}