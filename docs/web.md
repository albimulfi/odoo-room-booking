# Web mahasiswa (`/booking`)

Halaman web satu halaman (SPA) untuk pemohon. Berjalan di domain yang sama dengan Odoo
dan hanya memakai API `/api/v1` (lihat `api.md`), sehingga aturan bisnis sama dengan Odoo.

## Halaman

| Alamat | Isi | Endpoint yang dipakai |
|---|---|---|
| `#/login` | Masuk | `POST /auth/login` |
| `#/` | Beranda: kegiatan 7 hari ke depan, antrean persetujuan | `GET /bookings` |
| `#/rooms` | Cari ruangan (filter tanggal, jam, peserta, tipe, fasilitas) | `GET /rooms`, `/rooms/available`, `/rooms/<id>/slots` |
| `#/rooms/<id>/schedule?week=YYYY-MM-DD` | Jadwal mingguan satu ruangan. Kotak Terisi (sudah disetujui) tidak bisa diklik. Pengajuan yang menunggu persetujuan digabung per jam dengan jumlahnya dan tidak mengunci slot, jadi klik di atasnya tetap membuka formulir booking | `GET /rooms/<id>`, `GET /rooms/<id>/slots` |
| `#/new?room=..&date=..&from=..&to=..&n=..` atau `#/new?again=<id booking>` | Formulir booking baru; `again` menyalin booking lama (tanggal diusulkan minggu berikutnya) | `GET /bookings/<id>`, `GET /rooms/<id>`, `POST /bookings` || `#/bookings/<id>` | Detail, ajukan, batalkan, check-in, kehadiran peserta | `GET /bookings/<id>`, `POST .../submit`, `.../cancel`, `.../check-in`, `GET/POST/DELETE .../attendees` |
|`#/checkin/<token>`|

## Struktur berkas (addons/room_booking_web/static/web/)

`api.js` (pemanggil API) → `core.js` (router, tampilan, notifikasi) → `util.js` (tanggal, alamat)
→ `view-*.js` (halaman) → `main.js` (menjalankan aplikasi). Urutannya ditentukan di `index.html`.

## Aturan penting

- Semua teks dari server **wajib** lewat `RB.esc()` sebelum masuk HTML (pencegah XSS).
- Pilihan pencarian disimpan di alamat (`#/rooms?date=...`), jadi F5, tombol Back,
  dan tautan yang dibagikan menghasilkan halaman yang sama.
- Tombol aksi di detail booking ditentukan server (`can_submit`, `can_cancel`, `can_check_in`,
  `can_record_attendance`); web tidak mengulang aturan statusnya.
- Aturan bisnis (bentrok, kapasitas, jam operasional) hanya ada di server; web menampilkan pesannya.
- Cache berkas statis dipatahkan otomatis lewat `?v=` (waktu ubah berkas terbaru).