# Riwayat Perubahan RuangIn

Format mengikuti tag Git. Setiap tag menandai satu langkah pengerjaan yang sudah lolos test.

## 1.0.1 - Ikon RuangIn (Des 2026)
- Favicon bawaan Odoo diganti ikon RuangIn (pintu ruangan terbuka, hijau-teal dan emas): aplikasi web `/booking`
  (SVG, ICO, PNG 32 px, ikon layar utama ponsel 180 px) serta login dan backend lewat tema.

## 1.0.0 - Rilis pertama (Des 2026)
Rilis pertama RuangIn, sistem reservasi ruangan dan fasilitas kampus berbasis Odoo 17 (enam modul).

Isi rilis:
- Pencarian ruangan kosong, jadwal mingguan, pengajuan booking dengan validasi otomatis
  (bentrok, jadwal kuliah, kapasitas, jam operasional, batas bulanan, ketidakhadiran).
- Persetujuan per ruangan, penolakan otomatis pengajuan bersaing, antrean menurut wewenang.
- Check-in pemohon dan kehadiran peserta lewat QR yang berganti tiap menit, GPS opsional.
- Jadwal kuliah rutin dengan impor CSV, dashboard, dan laporan bulanan PDF.
- Aplikasi web mahasiswa `/booking` untuk ponsel dan akun portal berhak akses terbatas.

Verifikasi: seluruh test otomatis lulus pada pemasangan bersih, dan UAT 80 kasus lulus
(79 pada pengujian pertama, 1 temuan diperbaiki di 0.25.4).

Batasan yang diketahui: persetujuan hanya di backend, dosen dan staf masih pengguna internal,
pengajuan yang waktunya terlewat belum ditutup otomatis, email butuh server email keluar.
Rincian ada di README dan `docs/`.

## 0.25 - Hasil UAT dan dokumentasi akhir
- 0.25.5: test dashboard tidak lagi bergantung pada ada atau tidaknya data demo di database.
- 0.25.4: antrean Perlu Persetujuan hanya memuat pengajuan yang berada di bawah wewenang pengguna (temuan UAT):
  Approver melihat ruangan yang dikelolanya, Admin Fasilitas melihat semua. Kartu dashboard memakai antrean yang sama.
- 0.25.3: jam mulai booking pada test dikunci pagi hari agar test tidak gagal bila dijalankan mendekati tengah malam.
- 0.25.2: panduan pengguna per peran (`docs/panduan-pengguna.md`).
- 0.25.1: berkas `CHANGELOG.md`.

## 0.24 - Dokumentasi dan kerapian (Des 2026)
- 0.24.1: README dan dokumen alur proses ditulis ulang; aturan ruangan tanpa pengelola dibuat konsisten.
- 0.23.2: jendela check-in menjadi parameter `room_booking.checkin_early_minutes` (bawaan 15 menit).
- 0.23.1: versi aset web dihitung sekali per proses server; sidebar tema memakai `patch`; manifest memuat author dan website.

## 0.22 - Penyempurnaan web
- Tampilan dasar, ponsel dan aksesibilitas (tautan lewati ke konten, fokus terlihat, sasaran sentuh 44px).
- Keadaan pemuatan, kosong, dan galat yang seragam, dengan tombol Coba lagi.
- Kartu ruangan, garis status booking, dan kotak status pada detail booking.

## 0.21 - Beranda berfokus tindakan
- Kegiatan berikutnya dengan check-in cepat, daftar Perlu perhatian, dan kartu angka berfilter.

## 0.20 - Akun mahasiswa portal
- Grup `group_room_booking_portal`: mahasiswa hanya melihat datanya sendiri.
- Perlindungan kebocoran data lewat ORM dan JSON-RPC, aksi Jadikan mahasiswa portal, impor CSV akun.
- Mahasiswa portal diarahkan ke `/booking` dari `/web` dan login backend.

## 0.19 - Dashboard dan laporan
- Okupansi hanya untuk ruangan; peralatan dan kendaraan dihitung sebagai peminjaman terpisah.
- Laporan bulanan PDF memuat jam kuliah dan peminjaman barang.

## 0.18 - Pengerasan keamanan
- Batal dan kembalikan ke Draft hanya untuk pemohon, pengelola ruangan, dan Admin Fasilitas.
- Sistem satu kampus (`company_id` dihapus), login API hanya ke database dari `dbfilter`, pesan galat tidak membocorkan nama model.
- Dashboard tidak menulis ke database saat dibuka.

## 0.17 - Check-in QR
- Kode QR berganti tiap 60 detik, check-in peserta wajib login, layar proyektor untuk pemohon.
- Pemeriksaan lokasi (GPS) opsional per ruangan, nomor urut peserta menjaga kapasitas saat check-in serentak.

## 0.16 - Jadwal kuliah
- Jadwal kuliah mingguan berulang per ruangan mengunci slot, tampil di slot API dan jadwal mingguan web.
- Impor CSV jadwal kuliah; jam kuliah terpisah di dashboard dan laporan.

## 0.15 - Aturan booking
- Hanya booking Disetujui yang mengunci slot; jeda persiapan antar booking; batas pengajuan per bulan.
- Pengajuan bersaing otomatis ditolak saat satu disetujui; email keputusan.

## 0.14 - Penguatan sistem
- Penjaga alur kerja di server, zona waktu kampus tunggal, constraint anti-bentrok di database.
- NIM/NIP hanya terbaca pemilik dan approver; modul demo menolak dipasang di database produksi.

## 0.13 - Dashboard per jenis pemohon
- Pemakaian per jenis pemohon dan tombol laporan bulanan.

## 0.12 - Check-in dan jadwal mingguan
- Check-in peserta lewat QR, jadwal mingguan per ruangan, tambah ke kalender (ics), booking ulang.

## 0.11 - Persetujuan per ruangan
- Persetujuan oleh penanggung jawab tiap ruangan; menu aplikasi sendiri dengan ikon; palet pinus dan nama RuangIn.

## 0.10 - Modularisasi
- Pemisahan modul `room_booking_web` dan `room_booking_report`.

## 0.9 - Dashboard OWL
- Modul `room_booking_dashboard` dan struktur monorepo.

## 0.8 - Aplikasi web mahasiswa
- Aplikasi web `/booking` pertama.