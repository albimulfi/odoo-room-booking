{
    'name': 'Reservasi Ruangan - Laporan',
    'version': '17.0.1.0.0',
    'category': 'Services',
    'summary': 'Analisis pemakaian ruangan dan laporan bulanan (PDF)',
    'author': '[Albi Mulfi]',
    'website': 'https://github.com/albimulfi/odoo-room-booking',
    'license': 'LGPL-3',
    'depends': ['room_booking'],
    'data': [
        'security/ir.model.access.csv',
        'views/room_booking_report_views.xml',
        'report/room_booking_monthly_report_templates.xml',
        'views/room_booking_monthly_wizard_views.xml',
        'views/menu_views.xml',
    ],
    'application': False,
    'installable': True,
}