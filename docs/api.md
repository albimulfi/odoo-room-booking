# API Reservasi Ruangan (v1)

API JSON untuk aplikasi web/mobile. Semua endpoint ada di bawah `/api/v1`.
Aturan bisnis (kapasitas, jam operasional, bentrok, batas tidak hadir, jendela check-in)
dijalankan oleh model Odoo, sehingga hasilnya sama dengan tampilan Odoo.

## Ketentuan umum

**Autentikasi.** Memakai sesi Odoo (cookie `session_id`). Panggil `POST /auth/login`, lalu kirim
cookie yang sama pada permintaan berikutnya. Web harus satu domain dengan Odoo (tidak ada CORS).

**Format respons.**

```json
{"ok": true, "data": { ... }}
{"ok": false, "error": {"code": "validation_error", "message": "Aula 1 sudah dipesan ..."}}
```

**Permintaan.** `POST` dan `DELETE` wajib memakai header `Content-Type: application/json`
(body boleh `{}` bila tidak ada isian). Tanpa itu, respons `415`. Ini juga pengaman CSRF.

**Waktu.** Format ISO 8601. Tanpa offset (`2026-11-26T09:00`) dianggap zona waktu kampus
(parameter sistem `room_booking.timezone`, bawaan Asia/Jakarta). Respons selalu memuat offset (`2026-11-26T09:00+07:00`).

**Paginasi.** Daftar mendukung `limit` (1-100, bawaan 50) dan `offset`. Respons memuat `total`.

**Visibilitas.** Pengguna biasa hanya melihat booking miliknya. Booking milik orang lain tampak
`404` (bukan `403`). Approver dapat melihat semua booking, tetapi "booking saya" tetap hanya
milik sendiri.

## Kode error

| HTTP | `code` | Arti                                                                                                                                                     |
|---|---|----------------------------------------------------------------------------------------------------------------------------------------------------------|
| 400 | `validation_error` | Aturan bisnis menolak (kapasitas, bentrok, jam operasional, status tidak sesuai, dst.). Pesan diambil dari Odoo.                                         |
| 400 | `missing_field`, `missing_credentials` | Isian wajib kosong                                                                                                                                       |
| 400 | `invalid_parameter`, `invalid_datetime`, `invalid_range`, `invalid_json`, `no_database` | Isian atau parameter tidak valid                                                                                                                         |
| 401 | `unauthorized` | Belum login atau sesi berakhir                                                                                                                           |
| 401 | `invalid_credentials` | Email atau password salah                                                                                                                                |
| 403 | `forbidden` | Tidak berwenang. Pesan tidak memuat nama model atau grup internal Odoo                                                                                   |
| 404 | `not_found` | Data tidak ada (atau bukan milik pengguna)                                                                                                               |
| 409 | `duplicate` | Data kembar (mis. NIM yang sama pada satu booking)                                                                                                       |
| 409 | `busy` | Banyak peserta mencatat hadir bersamaan dan nomor urut terakhir direbut peserta lain; ulangi permintaan (halaman check-in web mengulang otomatis sekali) |
| 409 | `slot_conflict` | Dua persetujuan untuk slot yang sama terjadi bersamaan (ditolak oleh constraint database)                                                                |
| 415 | `unsupported_media_type` | Content-Type bukan application/json                                                                                                                      |
| 500 | `server_error` | Kesalahan tak terduga (detail ada di log server)                                                                                                         |

Pada error, perubahan yang setengah jalan dibatalkan (atomik): misalnya booking yang gagal
diajukan tidak meninggalkan draf.

## Autentikasi

| Metode | Path | Keterangan |
|---|---|--|
| GET | `/ping` | Cek layanan (tanpa login). `data.api_version` berisi versi API. |
| POST | `/auth/login` | Body: `login`, `password`. Database ditentukan server lewat `dbfilter` (lihat [deploy.md](deploy.md)); `db` kiriman klien diabaikan. Mengembalikan profil. |
| POST | `/auth/logout` | Mengakhiri sesi. |
| GET | `/me` | Profil: `id`, `name`, `login`, `campus_role`, `campus_role_label`, `campus_number (NIM/NIP milik sendiri; hanya Approver ke atas yang bisa membaca NIM/NIP orang lain, di luar API)`, `is_approver`. |
| GET | `/bookings/<id>/qr` | |
| POST | `/bookings/<id>/qr/reset` | |

`GET /checkin/<kode>` dan `POST /checkin/<kode>` wajib login (401 bila belum). `GET` mengembalikan info acara,
Ruangan dapat memeriksa lokasi peserta (pengaturan **Wajib di lokasi saat check-in**, default mati). `GET` memuat
`geo_required`. Bila `true`, `POST` harus menyertakan `latitude`, `longitude`, dan `accuracy` (meter, opsional).
Server menolak (`400`, `validation_error`) bila lokasi tidak dikirim, berada di luar radius ruangan, atau akurasinya
lebih buruk dari 2 x radius. Koordinat yang tidak masuk akal ditolak dengan `invalid_parameter`. Koordinat tidak
disimpan. Ruangan yang mematikan pemeriksaan ini mengabaikan koordinat yang dikirim.
`status` jendela check-in (`open`, `not_yet`, `closed`, `unavailable`), dan `you` (nama dan NIM / NIP akun yang
login). `POST` mencatat kehadiran akun yang login: nama dan NIM / NIP **diambil dari akun**, `source` selalu `qr`,
dan isian `name`, `identifier`, atau `source` dari klien diabaikan. Akun tanpa NIM / NIP ditolak (`400`,
`validation_error`). Akun yang sama hanya tercatat sekali per booking (pemindaian ulang menjawab `200` dengan
`already_recorded: true`). Peserta tanpa akun atau tanpa nomor dicatat manual oleh pemohon.

Semua endpoint dipakai sama oleh semua jenis akun (mahasiswa portal, dosen dan staf internal, Approver). Akun portal
hanya melihat booking dan peserta miliknya (booking orang lain menjawab `404`). `managers`, `approvers`, dan
`processed_by` tetap berisi nama pengelola dan penyetuju, karena itu memang ditampilkan ke pemohon.

## Data pilihan

`GET /meta` mengembalikan `room_types`, `purpose_types`, `booking_states`, `organizations`,
`facilities`, dan `checkin_early_minutes` (berapa menit sebelum acara check-in dibuka) untuk mengisi formulir.

## Ruangan

| Metode | Path | Keterangan |
|---|---|---|
| GET | `/rooms` | Filter: `q`, `room_type`, `min_capacity`, `facility_ids` (mis. `1,2`, semua harus dimiliki), `limit`, `offset` |
| GET | `/rooms/<id>` | Detail (menambah `description`) |
| GET | `/rooms/available` | Wajib `start`, `end`. Opsional `attendees`, `room_type`, `facility_ids`. Hanya ruangan kosong dan buka pada rentang itu. |
| GET | `/rooms/<id>/slots` | Slot terisi tanpa data pemesan. `date_from`, `date_to` (bawaan 7 hari, maks 62 hari). Setiap item punya `status`: `approved` (Terisi), `submitted` (Menunggu persetujuan, tidak mengunci slot), atau `class` (jadwal kuliah rutin, dengan `title` berisi keterangan kuliah) |

hanya booking Disetujui yang membuat ruangan dianggap terisi

## Booking

| Metode | Path | Keterangan |
|---|---|---|
| POST | `/bookings` | Buat booking. Body: `room_id`, `start`, `end`, `purpose`, opsional `purpose_type`, `attendees`, `organization_id`, `notes`, `submit` (bawaan `true`). Respons `201`. |
| GET | `/bookings` | Booking saya. Filter: `state`, `date_from`, `date_to`, `limit`, `offset` |
| GET | `/bookings/<id>` | Detail |
| GET | `/bookings/<id>/ics` | Unduh berkas kalender `.ics` (Diajukan: tentatif, Disetujui: pasti; pengingat 30 menit). Status lain: `409 calendar_unavailable` |
| POST | `/bookings/<id>/submit` | Ajukan draf |
| POST | `/bookings/<id>/cancel` | Hanya pemohon, pengelola ruangan, atau Admin Fasilitas (selain itu 403 forbidden) |
| POST | `/bookings/<id>/check-in` | Pemohon konfirmasi acara dimulai (booking Disetujui, mulai `checkin_early_minutes` menit sebelum acara, bawaan 15, sampai selesai) |

Contoh membuat booking:

```json
POST /api/v1/bookings
{"room_id": 1, "start": "2026-11-26T09:00", "end": "2026-11-26T11:00",
 "purpose": "Rapat HIMA", "purpose_type": "student_activity", "attendees": 5}
```

Status booking: `draft`, `submitted`, `approved`, `rejected`, `done`, `no_show`, `cancelled`.
Bidang bantu di respons: `can_submit, can_cancel, can_check_in, can_record_attendance, can_add_to_calendar`.

## Kehadiran peserta

Hanya untuk booking berstatus `approved` atau `done`. Jumlah hadir dibatasi kapasitas
ruangan. Melebihi jumlah yang didaftarkan hanya memberi tanda `over_registered`.

| Metode | Path | Keterangan |
|---|---|---|
| GET | `/bookings/<id>/attendees` | Daftar hadir + `registered`, `present`, `over_registered` |
| POST | `/bookings/<id>/attendees` | Catat hadir secara manual. Body: `name` (wajib), `identifier` (NIM/NIP/ID, opsional). `source` selalu `manual` (kiriman klien diabaikan). Respons `201`. |
| DELETE | `/bookings/<id>/attendees/<attendee_id>` | Hapus catatan |

Setiap peserta mendapat nomor urut (`seq`) yang unik per booking dan tidak melebihi kapasitas ruangan, sehingga
kapasitas tetap terjaga walau banyak peserta mencatat hadir bersamaan. Peserta tanpa NIM / NIP tidak boleh memakai nama
yang sama dua kali pada satu booking (`400`, `validation_error`); isi NIM / NIP atau bedakan namanya.

Kode check-in berganti tiap `room_booking.qr_rotation_seconds` (bawaan 60 detik). Bentuknya `<id booking>-<tanda tangan>`
dan dihitung dari rahasia booking, jadi tidak disimpan. Server menerima kode jendela sekarang dan jendela
sebelumnya. `GET /bookings/<id>/qr` mengembalikan kode di `token`, sisa detik sebelum berganti di `expires_in`,
dan lama putaran di `rotates_every`. Kode yang kedaluwarsa dijawab `404 not_found`. `POST /bookings/<id>/qr/reset`
mengganti rahasia sehingga semua kode yang beredar langsung tidak berlaku.

## Contoh dengan PowerShell

```powershell
$body = @{ login = 'mhs@kampus.test'; password = '...' } | ConvertTo-Json
Invoke-RestMethod -Uri http://localhost:8083/api/v1/auth/login -Method Post `
  -ContentType 'application/json' -Body $body -SessionVariable s
Invoke-RestMethod "http://localhost:8083/api/v1/rooms/available?start=2026-11-26T09:00&end=2026-11-26T11:00&attendees=5" -WebSession $s
```

## Rencana lanjutan

- Check-in peserta mandiri lewat QR atau kartu (kolom `source` sudah disiapkan).
- Endpoint untuk approver (setujui/tolak) bila diperlukan oleh web.