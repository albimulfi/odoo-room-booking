{
    'name': 'Reservasi Ruangan - Dashboard',
    'version': '17.0.1.0.0',
    'category': 'Services',
    'summary': 'Dashboard ringkasan reservasi ruangan untuk approver dan admin fasilitas',
    'author': '[Albi Mulfi]',
    'website': 'https://github.com/albimulfi/odoo-room-booking',
    'license': 'LGPL-3',
    'depends': ['room_booking', 'room_booking_report'],
    'data': [
        'views/dashboard_menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'room_booking_dashboard/static/src/js/dashboard.js',
            'room_booking_dashboard/static/src/xml/dashboard.xml',
            'room_booking_dashboard/static/src/scss/dashboard.scss',
        ],
    },
    'installable': True,
    'application': False,
}