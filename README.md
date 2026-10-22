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
Odoo 17.0 (Community), PostgreSQL, Python 3.10+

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

## Parameter sistem (opsional)
Settings → Technical → System Parameters

| Key | Bawaan | Fungsi |
|---|---|---|
| `room_booking.noshow_grace_minutes` | 15 | Toleransi check-in setelah acara dimulai |
| `room_booking.reminder_hours` | 24 | Pengingat approver setelah menunggu sekian jam |
| `room_booking.max_no_show` | 3 | Batas tidak hadir dalam 30 hari (0 = nonaktif) |

## Menjalankan test
```
python odoo-bin -c odoo.conf -d test_room -i room_booking --test-tags /room_booking --stop-after-init
```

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