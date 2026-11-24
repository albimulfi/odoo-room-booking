{
    'name': 'Reservasi Ruangan & Fasilitas',
    'version': '17.0.5.0.0',
    'category': 'Services',
    'summary': 'Booking ruangan/fasilitas dengan approval dan deteksi bentrok jadwal',
    'description': """
Modul reservasi ruangan dan fasilitas:

- Master ruangan/fasilitas beserta kapasitas dan jam operasional
- Booking dengan kalender, workflow approval, dan deteksi bentrok jadwal
- Hak akses berbasis role: Pengguna, Approver, Admin Fasilitas
    """,
    'author': '[Albi Mulfi]',
    'website': 'https://github.com/albimulfi/odoo-room-booking',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/room_booking_security.xml',
        'security/ir.model.access.csv',
        'data/ir_sequence_data.xml',
        'data/mail_template_data.xml',
        'data/ir_cron_data.xml',
        'views/room_room_views.xml',
        'views/room_organization_views.xml',
        'views/res_users_views.xml',
        'views/room_booking_views.xml',
        'views/room_booking_slot_views.xml',
        'views/room_booking_report_views.xml',
        'views/room_booking_dashboard_views.xml',
        'report/room_booking_monthly_report_templates.xml',
        'views/room_booking_monthly_wizard_views.xml',
        'views/booking_reject_wizard_views.xml',
        'views/room_availability_wizard_views.xml',
        'views/menu_views.xml',
    ],
    'demo': [],
    'application': True,
    'installable': True,
}