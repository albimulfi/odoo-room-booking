{
    'name': 'RuangIn - Theme',
    'version': '17.0.1.0.0',
    'summary': 'Tema tampilan untuk sistem reservasi ruangan (RuangIn)',
    'category': 'Theme/Backend',
    'author': 'Albi Mulfi',
    'website': 'https://github.com/albimulfi/odoo-room-booking',
    'depends': ['web'],
    'assets': {
        'web._assets_primary_variables': [
            ('prepend', 'room_booking_theme/static/src/scss/primary_variables.scss'),
        ],
        'web.assets_backend': [
            'room_booking_theme/static/src/scss/backend.scss',
            'room_booking_theme/static/src/scss/sidebar.scss',
            'room_booking_theme/static/src/scss/apps_menu.scss',
            'room_booking_theme/static/src/js/app_icon.js',
            'room_booking_theme/static/src/js/sidebar.js',
            'room_booking_theme/static/src/js/webclient_patch.js',
            'room_booking_theme/static/src/xml/sidebar.xml',
            'room_booking_theme/static/src/xml/apps_menu.xml',
        ],
        'web.assets_frontend': [
            'room_booking_theme/static/src/scss/login.scss',
        ],
    },
    'data': ['views/login_templates.xml', 'views/layout_templates.xml'],
    'application': False,
    'installable': True,
    'license': 'LGPL-3',

}