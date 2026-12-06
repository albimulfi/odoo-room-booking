# Reservasi Ruangan & Fasilitas Kampus (Odoo 17)

Modul custom Odoo 17 untuk memesan, menyetujui, dan memantau penggunaan ruangan dan fasilitas kampus.
Dikembangkan sebagai project akhir magang.

## Fitur
- Master ruangan: tipe kampus, kapasitas, jam operasional, fasilitas, pengelola
- Workflow booking: Draft → Diajukan → Disetujui/Ditolak → Selesai / Tidak Hadir
- Validasi otomatis: bentrok jadwal, kapasitas, jam operasional, batas tidak hadir
- Pencarian ruangan kosong dan kalender ketersediaan (tanpa detail pemesan)
- Check-in dan pelepasan slot otomatis bila tidak hadir (cron)
- Notifikasi approval (aktivitas dan template email)
- Approval per pengelola ruangan, kategori keperluan, organisasi/unit
- Hak akses: Pengguna, Approver, Admin Fasilitas

## Persyaratan
Odoo 17.0 (Community), PostgreSQL (dengan ekstensi `btree_gist`, dipasang otomatis oleh modul; jika pengguna database tidak berhak, pasang sekali dengan `CREATE EXTENSION btree_gist;` lewat superuser), Python 3.10+

## Instalasi
1. Clone ke dalam folder addons dengan nama folder `room_booking`:
```
   git clone https://github.com/albimulfi/odoo-room-booking.git room_booking
```
2. Tambahkan folder induknya ke `addons_path` pada file konfigurasi Odoo.
3. Install modul:
```
   python odoo-bin -c odoo.conf -d NAMA_DB -i room_booking
```

Data contoh untuk demo ada di modul terpisah `room_booking_demo` (lihat [docs/demo.md](docs/demo.md)).
**Jangan dipasang di produksi.**

## API

Dokumentasi lengkap ada di [docs/api.md](docs/api.md).
Dokumentasi web mahasiswa ada di [docs/web.md](docs/web.md)
Panduan deploy (termasuk `dbfilter` yang wajib) ada di [docs/deploy.md](docs/deploy.md).
Cara menambah dan mengubah akun mahasiswa (pengguna portal) ada di [docs/akun-mahasiswa.md](docs/akun-mahasiswa.md).

## Menjalankan test

Test API memakai permintaan HTTP sungguhan. Karena `dbfilter` di file konfigurasi mengunci
server ke database kerja, saat test selalu sertakan `--db-filter` yang cocok dengan database
test:

```powershell
python odoo-bin -c odoo_room.CONF -d db_test --db-filter='^db_test$' -i room_booking --test-tags /room_booking --stop-after-init
```

Untuk database test yang sudah pernah dipasang, ganti `-i` dengan `-u` agar jauh lebih cepat.
Target: `0 failed, 0 error(s)`.

## Parameter sistem (opsional)
Settings → Technical → System Parameters

| Key                                 | Bawaan | Fungsi |
|-------------------------------------|---|---|
| `room_booking.noshow_grace_minutes` | 15 | Toleransi check-in setelah acara dimulai |
| `room_booking.checkin_early_minutes` | 15 | Check-in (pemohon dan peserta QR) dibuka sekian menit sebelum acara dimulai (0 = tepat saat mulai). Nilai bukan angka memakai 15 |
| `room_booking.reminder_hours`       | 24 | Pengingat approver setelah menunggu sekian jam |
| `room_booking.max_no_show`          | 3 | Batas tidak hadir dalam 30 hari (0 = nonaktif) |
| `room_booking.buffer_minutes`       | 0 | Jeda persiapan (menit) antara booking Disetujui dan booking berikutnya di ruangan yang sama |
| `room_booking.max_monthly_requests` | 3 | Batas pengajuan per pemohon per bulan kegiatan (0 = tanpa batas). Draft, Ditolak, dan Dibatalkan tidak dihitung |
| `room_booking.qr_rotation_seconds`  | 60 | Lama berlaku kode QR check-in sebelum berganti (minimal 10). Kode jendela sebelumnya masih diterima |
| `room_booking.public_base_url`      || alamat dasar yang dimasukkan ke QR|

## Menjalankan test
```
python odoo-bin -c odoo.conf -d test_room -i room_booking --test-tags /room_booking --stop-after-init
```

## Batasan Sistem
Sistem ini dirancang untuk **satu kampus** (satu perusahaan Odoo). Data ruangan dan booking tidak dipisahkan per
perusahaan, dan tidak ada field `company_id` pada modelnya. Penggunaan di beberapa kampus dalam satu database
membutuhkan pekerjaan tambahan (field perusahaan, record rule, dan `check_company`).


## Roadmap
- [x] Booking, approval, dan deteksi bentrok
- [x] Cari ruangan kosong, check-in, dan notifikasi
- [x] Fokus kampus (kategori keperluan, organisasi, pengelola ruangan)
- [ ] Reporting dan dashboard
- [ ] Kehadiran peserta
- [ ] API dan web untuk pengguna

## Catatan riwayat commit
Commit awal adalah impor bertahap dari pekerjaan yang sudah berjalan, sehingga hanya commit terbaru
yang dijamin dapat di-install. Pengembangan berikutnya dilakukan per langkah kecil.