# Akun mahasiswa (pengguna portal)

Mahasiswa memakai RuangIn lewat web (`/booking`) sebagai **pengguna portal**: mereka tidak punya akses ke
backend Odoo, tidak melihat akun, kontak, atau booking orang lain, dan hanya melihat booking miliknya.
Dosen dan staf tetap pengguna internal (grup Pengguna, Approver, atau Admin Fasilitas).

## Menambah mahasiswa baru: impor CSV
1. Buka **Pengaturan > Pengguna & Perusahaan > Pengguna**, lalu **Favorit > Impor rekaman**.
2. Gunakan berkas contoh [contoh-impor-mahasiswa.csv](contoh-impor-mahasiswa.csv). Kolom `groups_id/id` harus
   berisi `room_booking.group_room_booking_portal`.
3. Pengimpor harus punya hak **Administration (Access Rights)** dan juga peran **Admin Fasilitas** (kolom NIM / NIP
   hanya dapat diisi oleh Approver ke atas).
4. Jangan menaruh password di berkas CSV. Setelah impor, kirim undangan: pilih akunnya, lalu
   **Action > Kirim instruksi reset password** (butuh SMTP; lihat [deploy.md](deploy.md)). Tanpa SMTP, atur
   password satu per satu lewat tombol **Ubah password** (**Action > Ubah password**).

## Mengubah akun mahasiswa yang sudah ada menjadi portal
1. Cadangkan database lebih dulu. Akun yang sudah berubah tidak otomatis dikembalikan.
2. Buka daftar **Pengguna**, lalu pasang filter **Mahasiswa (belum portal)**.
3. Pilih akunnya, lalu **Action > Jadikan mahasiswa portal**.

Aturan aksi ini:
- Hanya akun dengan Jenis Pengguna Kampus **Mahasiswa**. Jenis pengguna dan NIM tidak berubah.
- Akun Approver, Admin Fasilitas, administrator, dan akun Anda sendiri ditolak. Bila ada satu saja yang ditolak,
  **tidak ada akun yang diubah** dan pesan menyebut nama yang bermasalah.
- Akun yang sudah portal dilewati.
- Riwayat booking tetap milik mahasiswa itu.

Mengembalikan akun menjadi internal tidak disediakan sebagai aksi: ubah Jenis Pengguna dan grupnya manual
lewat formulir Pengguna bila benar-benar perlu.