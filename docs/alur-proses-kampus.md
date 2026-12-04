# Alur proses reservasi ruangan kampus

## Peran
- **Pemohon:** mahasiswa, dosen, atau staf; dapat mengatasnamakan organisasi atau unit.
- **Pengelola ruangan:** petugas sarana prasarana atau kepala lab yang berwenang menyetujui ruangan tertentu.
- **Admin fasilitas:** mengelola data ruangan, organisasi, dan dapat memproses semua ruangan.
- **Manajemen:** membaca laporan penggunaan ruangan.

## Alur
1. Pemohon mencari ruangan kosong sesuai waktu, jumlah peserta, dan fasilitas.
2. Pemohon membuat booking: kategori keperluan, nama kegiatan, organisasi (jika ada), dan jumlah peserta.
3. Saat diajukan, sistem memeriksa aturan otomatis: bentrok dengan booking yang sudah Disetujui, kapasitas, jam operasional, dan riwayat tidak hadir. Pengajuan yang masih menunggu tidak mengunci slot, jadi beberapa pemohon boleh mengajukan slot yang sama dan approver memilih salah satunya. Slot terkunci saat booking disetujui.
4. Pengelola ruangan menerima tugas, lalu menyetujui atau menolak (dengan alasan). Ruangan tanpa pengelola dapat diproses Approver mana pun.
5. Hari-H, pemohon check-in. Jika 15 menit setelah mulai tidak check-in, status menjadi Tidak Hadir dan slot dilepas.
6. Peserta check-in dengan memindai QR yang ditampilkan pemohon di layar atau proyektor. QR berganti tiap menit dan peserta wajib login; nama dan NIM / NIP tercatat dari akun. Peserta tanpa akun atau tanpa NIM / NIP dicatat manual oleh pemohon.
7. Admin Fasilitas dapat mewajibkan peserta berada di sekitar ruangan saat check-in (lintang, bujur, dan radius diisi di data ruangan; bawaannya mati). Pemeriksaan ini mencegah check-in dari tempat jauh, tetapi tidak kebal pemalsuan lokasi, dan di server produksi butuh HTTPS.
8. Kehadiran peserta dicatat.
9. Seluruh data masuk laporan.

## Aturan 
1. Ruangan tanpa penanggung jawab tidak bisa diajukan, hanya penanggung jawab ruangan atau Admin Fasilitas yang memproses, dan memproses booking milik sendiri hanya boleh Admin Fasilitas.
2. Booking yang sudah melewati batas toleransi mulai (parameter noshow_grace_minutes, bawaan 15 menit) tidak bisa disetujui lagi, hanya bisa ditolak
3. N. Antar booking di ruangan yang sama dapat diberi jeda persiapan (parameter `room_booking.buffer_minutes`, bawaan 0 menit). Pengajuan yang jaraknya kurang dari jeda dengan booking Disetujui ditolak, di sisi sebelum maupun sesudah. Jeda hanya dijaga oleh pemeriksaan aplikasi, sedangkan constraint database hanya mencegah bentrok persis.
4. Pengelola ruangan menerima tugas, lalu menyetujui atau menolak (dengan alasan). Ruangan tanpa pengelola dapat diproses Approver mana pun. Saat membuka pengajuan, approver melihat peringatan bila ada pengajuan lain yang bersaing untuk slot yang sama. Saat satu pengajuan disetujui, pengajuan bersaing lainnya otomatis ditolak dengan alasan standar. Pemohon yang disetujui maupun yang ditolak menerima email.
5. N. Jadwal kuliah rutin (Konfigurasi > Jadwal Kuliah) menutup ruangan pada hari dan jam tersebut. Pengajuan yang bersinggungan dengan jadwal kuliah ditolak sistem, dan jadwal kuliah tidak melalui persetujuan.
6. Pembatalan dan pengembalian ke Draft hanya boleh dilakukan oleh pemohon booking itu, pengelola ruangan tersebut, atau Admin Fasilitas. Approver ruangan lain tidak dapat membatalkan booking yang bukan wewenangnya.