# Modul data demo (`room_booking_demo`)

Hanya untuk demo dan presentasi. **Jangan dipasang di server produksi.**

## Isinya
Ruangan contoh, organisasi, akun contoh (login `demo_*@kampus.demo`) termasuk akun Approver (Dekan, Kepala Lab), dan riwayat booking beberapa minggu yang tanggalnya relatif terhadap hari ini. Data dimuat sekali, saat modul dipasang.
Akun mahasiswa contoh dibuat sebagai pengguna portal (hanya web RuangIn); dosen dan staf tetap pengguna internal.

## Pengaman
- Modul menolak dipasang bila database dibuat tanpa data demo Odoo, kecuali parameter sistem
  `room_booking_demo.allow` bernilai `1`.
- Semua akun contoh memakai satu password. Bawaannya ada di kode (khusus demo); ganti dengan parameter sistem
  `room_booking_demo.password` **sebelum** modul dipasang.

## Membuat database demo
Cara mudah: buat database baru dengan data demo (jangan pakai `--without-demo`), lalu pasang:

    python odoo-bin -c odoo.conf -d db_demo -i room_booking,room_booking_demo

Untuk database tanpa data demo: pasang `room_booking` dulu, isi parameter di Odoo shell, lalu pasang modul demo:

    python odoo-bin -c odoo.conf -d db_demo -i room_booking --without-demo=all --stop-after-init
    python odoo-bin shell -c odoo.conf -d db_demo
    >>> env['ir.config_parameter'].sudo().set_param('room_booking_demo.allow', '1'); env.cr.commit()
    python odoo-bin -c odoo.conf -d db_demo -i room_booking_demo --stop-after-init

Cara paling bersih membuang data demo adalah menghapus database demonya.