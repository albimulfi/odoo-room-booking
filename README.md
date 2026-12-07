# RuangIn: Reservasi Ruangan & Fasilitas Kampus (Odoo 17)

Modul custom Odoo 17 untuk memesan, menyetujui, dan memantau penggunaan ruangan dan fasilitas kampus.
Dikembangkan sebagai project akhir magang.

## Fitur
- Master ruangan: tipe kampus, kapasitas, jam operasional, fasilitas, pengelola
- Workflow booking: Draft → Diajukan → Disetujui/Ditolak → Selesai / Tidak Hadir
- Validasi otomatis: bentrok jadwal (hanya booking Disetujui yang mengunci slot), kapasitas, jam operasional,
  jeda persiapan, batas pengajuan bulanan, batas tidak hadir
- Jadwal kuliah rutin per semester yang menutup ruangan, dengan impor CSV
- Pencarian ruangan kosong dan kalender ketersediaan (tanpa detail pemesan)
- Check-in pemohon dan pelepasan slot otomatis bila tidak hadir (cron)
- Kehadiran peserta lewat QR yang berganti tiap menit (login wajib, GPS opsional per ruangan) atau dicatat manual
- Notifikasi persetujuan (aktivitas dan email)
- Approval per pengelola ruangan, kategori keperluan, organisasi/unit
- Laporan bulanan (PDF) dan dashboard; peminjaman peralatan dan kendaraan dihitung terpisah dari okupansi ruangan
- REST API `/api/v1` dan web untuk pemohon di `/booking`; mahasiswa memakai akun portal
- Hak akses: Mahasiswa (portal), Pengguna, Approver, Admin Fasilitas

## Modul

Semua modul ada di folder `addons/`.

| Modul | Fungsi |
|---|---|
| `room_booking` | Inti: ruangan, booking, persetujuan, jadwal kuliah, check-in QR, REST API |
| `room_booking_web` | Web pemohon di `/booking` |
| `room_booking_report` | Analisis pemakaian dan laporan bulanan (PDF) |
| `room_booking_dashboard` | Dashboard untuk approver dan Admin Fasilitas |
| `room_booking_theme` | Tema backend dan halaman login |
| `room_booking_demo` | Data contoh untuk demo. **Jangan dipasang di produksi** |

## Persyaratan
Odoo 17.0 (Community), PostgreSQL (dengan ekstensi `btree_gist`, dipasang otomatis oleh modul; jika pengguna database tidak berhak, pasang sekali dengan `CREATE EXTENSION btree_gist;` lewat superuser), Python 3.10+

## Instalasi
1. Clone repositori (nama folder bebas):
```
   git clone https://github.com/albimulfi/odoo-room-booking.git
```
2. Tambahkan folder **`addons` di dalam hasil clone** ke `addons_path` pada file konfigurasi Odoo
   (bukan folder induk repositori). Contoh:
```
   addons_path = D:\Odoo17\odoo17\addons,D:\Odoo17\odoo17\odoo\addons,D:\Odoo17\modul_custom\room_booking\addons
```
3. Install modul. Modul inti cukup `room_booking`; tambahkan modul lain sesuai kebutuhan:
```
   python odoo-bin -c odoo.conf -d NAMA_DB -i room_booking,room_booking_web,room_booking_report,room_booking_dashboard,room_booking_theme
```

Data contoh untuk demo ada di modul terpisah `room_booking_demo` (lihat [docs/demo.md](docs/demo.md)).
**Jangan dipasang di produksi.**

## Dokumentasi

| Dokumen | Isi |
|---|---|
| [docs/alur-proses-kampus.md](docs/alur-proses-kampus.md) | Peran, alur, dan aturan reservasi |
| [docs/api.md](docs/api.md) | REST API `/api/v1` |
| [docs/web.md](docs/web.md) | Web mahasiswa di `/booking` |
| [docs/deploy.md](docs/deploy.md) | Panduan deploy (termasuk `dbfilter` yang wajib) |
| [docs/akun-mahasiswa.md](docs/akun-mahasiswa.md) | Menambah dan mengubah akun mahasiswa (pengguna portal) |
| [docs/jadwal-kuliah.md](docs/jadwal-kuliah.md) | Jadwal kuliah rutin dan impor CSV |
| [docs/dashboard.md](docs/dashboard.md) | Dashboard dan okupansi |
| [docs/demo.md](docs/demo.md) | Modul data demo |
| [docs/panduan-pengguna.md](docs/panduan-pengguna.md) | Panduan pengguna |
| [CHANGELOG.md](CHANGELOG.md) | Riwayat perubahan |


## Menjalankan test

Test API memakai permintaan HTTP sungguhan. Karena `dbfilter` di file konfigurasi mengunci
server ke database kerja, saat test selalu sertakan `--db-filter` yang cocok dengan database
test:

```powershell
python odoo-bin -c odoo_room.CONF -d db_test --db-filter='^db_test$' -i room_booking,room_booking_web,room_booking_report,room_booking_dashboard --test-tags /room_booking,/room_booking_web,/room_booking_report,/room_booking_dashboard --stop-after-init
```

Untuk database test yang sudah pernah dipasang, ganti `-i` dengan `-u` agar jauh lebih cepat.
Target: `0 failed, 0 error(s)`. Log dapat memuat enam baris `ERROR` yang menyebut constraint database
(`attendee_identifier_unique`, `no_active_overlap`, `attendee_seq_unique`, masing-masing dua kali). Itu dicatat
Odoo saat test sengaja melanggar constraint, bukan kegagalan; yang dihitung adalah ringkasan `failed` dan `error(s)`.

## Parameter sistem (opsional)
Settings → Technical → System Parameters

| Key                                 | Bawaan | Fungsi |
|-------------------------------------|---|---|
| `room_booking.timezone`             | Asia/Jakarta | Zona waktu kampus; dipakai konstraint, pencarian ruang kosong, API, email, dashboard, dan laporan |
| `room_booking.noshow_grace_minutes` | 15 | Toleransi check-in setelah acara dimulai |
| `room_booking.checkin_early_minutes` | 15 | Check-in (pemohon dan peserta QR) dibuka sekian menit sebelum acara dimulai (0 = tepat saat mulai). Nilai bukan angka memakai 15 |
| `room_booking.reminder_hours`       | 24 | Pengingat approver setelah menunggu sekian jam |
| `room_booking.max_no_show`          | 3 | Batas tidak hadir dalam 30 hari (0 = nonaktif) |
| `room_booking.buffer_minutes`       | 0 | Jeda persiapan (menit) antara booking Disetujui dan booking berikutnya di ruangan yang sama |
| `room_booking.max_monthly_requests` | 3 | Batas pengajuan per pemohon per bulan kegiatan (0 = tanpa batas). Draft, Ditolak, dan Dibatalkan tidak dihitung |
| `room_booking.qr_rotation_seconds`  | 60 | Lama berlaku kode QR check-in sebelum berganti (minimal 10). Kode jendela sebelumnya masih diterima |
| `room_booking.public_base_url`      | (kosong) | Alamat dasar yang dimasukkan ke QR |

## Batasan Sistem
Sistem ini dirancang untuk **satu kampus** (satu perusahaan Odoo). Data ruangan dan booking tidak dipisahkan per
perusahaan, dan tidak ada field `company_id` pada modelnya. Penggunaan di beberapa kampus dalam satu database
membutuhkan pekerjaan tambahan (field perusahaan, record rule, dan `check_company`).

## Roadmap
- [x] Booking, approval, dan deteksi bentrok
- [x] Cari ruangan kosong, check-in, dan notifikasi
- [x] Fokus kampus (kategori keperluan, organisasi, pengelola ruangan)
- [x] Reporting (laporan bulanan PDF) dan dashboard
- [x] Kehadiran peserta (QR berganti tiap menit, GPS opsional, pencatatan manual)
- [x] REST API dan web untuk pengguna; mahasiswa sebagai pengguna portal
- [x] Jadwal kuliah rutin per semester dengan impor CSV
- [x] Hanya booking Disetujui yang mengunci slot, jeda persiapan, dan batas pengajuan bulanan

Belum dikerjakan (kandidat pengembangan, belum diputuskan):
- [ ] Antrean persetujuan di web (persetujuan sekarang dikerjakan di backend Odoo)
- [ ] Penutupan otomatis pengajuan yang waktunya sudah lewat
- [ ] Booking rutin mingguan atau semester, dan daftar tunggu
- [ ] Notifikasi lewat WhatsApp

## Catatan riwayat commit
Commit awal adalah impor bertahap dari pekerjaan yang sudah berjalan, sehingga hanya commit terbaru
yang dijamin dapat di-install. Pengembangan berikutnya dilakukan per langkah kecil.