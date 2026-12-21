# Dashboard TNA Sekretariat BPSDMP — Login Administrator dan Pegawai

## Yang sudah diperbaiki

Tampilan dashboard administrator mengikuti desain pilihan sebelumnya: sidebar, logo Kemendag, grafik, filter nama/atasan/jabatan dan rekomendasi. Sumber data kini berada **di server**, bukan HTML statis publik.

Data: **25 pegawai, 25 validasi** (19 dikonfirmasi, 4 perlu penyesuaian, 2 perlu klarifikasi), serta skor teknis Catur **4**.

- **Administrator**: melihat semua data, memakai filter dan unduh CSV, serta mengaktifkan/menonaktifkan akun pegawai.
- **Pegawai**: hanya dapat melihat profil, 8 indikator teknis, 27 jawaban Mansoskul (9 kompetensi), validasi atasan dan rekomendasi **miliknya sendiri**.
- Pengaturan akses dilakukan **di server**. Mengubah URL atau menebak nomor pegawai tidak membuka data orang lain.

## Cara menjalankan pada komputer Windows (untuk pemeriksaan internal)

1. Ekstrak ZIP ke folder pribadi di komputer Administrator. **Jangan bagikan ZIP ini ke pegawai** karena berisi data seluruh pegawai.
2. Pastikan Python 3.11 atau lebih baru terpasang.
3. Klik **Pertama_Kali_Windows.bat**. Buat username dan password Administrator minimal 12 karakter. **Tidak ada password bawaan**.
4. Klik **Jalankan_Lokal_Windows.bat**, lalu akses http://127.0.0.1:8000.
5. Masuk sebagai Administrator, pilih **Manajemen Akun**. Username sudah tersedia dan **berbeda untuk setiap pegawai**.
6. Ada dua pilihan untuk memberikan password berbeda kepada setiap pegawai:
   - **Buat Password Awal**: sistem menghasilkan password acak unik, ditampilkan **hanya sekali** kepada Administrator. Sampaikan username dan password secara pribadi kepada pegawai terkait. Setelah login pertama, pegawai **wajib mengganti password** sebelum bisa melihat data TNA.
   - **Tautan Aktivasi**: kirim tautan aktivasi pribadi, berlaku 24 jam dan sekali pakai, agar pegawai membuat password sendiri.
7. Setelah pegawai membuat password pribadi, mereka login memakai username masing-masing dan hanya dapat membaca data TNA miliknya.
8. Untuk mengakhiri aplikasi lokal, tutup jendela perintah yang menjalankan server.

PENTING: URL aktivasi yang dibuat saat server berjalan pada komputer lokal hanya bisa dibuka pada komputer tersebut. Untuk pegawai di perangkat lain, **aplikasi harus di-host di server HTTPS** terlebih dahulu.

## Agar dapat digunakan pada alamat https://kemend.ag/Dashboard-TNA-SETBPSDMP

Versi HTML lama, jika diunggah ke GitHub Pages, **tidak dapat secara aman memberi akses berbeda kepada setiap pegawai**. Sistem yang sudah dibuat di sini menggunakan **Python FastAPI + database SQLite**, sehingga harus dipasang di server yang mendukung backend dan penyimpanan persisten.

Langkah deployment yang harus dilakukan oleh pengelola TI:

1. Siapkan hosting internal atau server HTTPS yang menjalankan aplikasi Python/ASGI atau Docker.
2. Pindahkan seluruh folder ini ke server pribadi dan buat volume database persisten (`/data` jika menggunakan Dockerfile). **Jangan mengunggah sumber data/ZIP ke repositori publik atau public folder.**
3. Pasang dependensi dari `requirements.txt`.
4. Tetapkan `TNA_PUBLIC_BASE_URL=https://alamat-server-aman` dan `TNA_COOKIE_SECURE=1`.
5. Jalankan `python manage.py init-admin` pada server (atau di dalam container) untuk membuat password Administrator. Jangan menaruh password di source code, URL, atau percakapan.
6. Jalankan `uvicorn app:app --host 0.0.0.0 --port 8000` **di belakang reverse proxy HTTPS** (atau gunakan Dockerfile).
7. Setelah uji login berhasil, arahkan tujuan shortlink `https://kemend.ag/Dashboard-TNA-SETBPSDMP` ke alamat server HTTPS tersebut. Mengubah shortlink memerlukan hak admin pengelola pemendek URL.
8. Siapkan backup database `auth.sqlite3`, pantau pembaruan keamanan sistem, serta batasi akses ke server dan folder `private`.

**Berkas yang diserahkan belum diterapkan ke shortlink aktif.** Penempatan pada hosting dan perubahan tujuan shortlink memerlukan akses administrator hosting/kemend.ag.

## Pengamanan yang diterapkan

- Kata sandi menggunakan Argon2id dengan salt, bukan teks biasa.
- Sesi disimpan dan diverifikasi di server, cookie HttpOnly dan Secure (untuk HTTPS produksi).
- Perlindungan CSRF untuk formulir/perintah perubahan akun.
- Batas percobaan login; akun nonaktif segera kehilangan akses.
- Tautan aktivasi sekali pakai selama 24 jam.
- Pilihan password awal setiap pegawai dihasilkan secara acak dengan sumber kriptografis aman, di-hash di database, tampil hanya satu kali kepada admin, dan wajib diganti saat login pertama.
- Jika admin membuat password awal baru, semua sesi akun bersangkutan dicabut, dan password sebelumnya tidak berlaku.
- Setiap permintaan pegawai ditautkan ke `employee_id` miliknya dari sesi login; id yang dikirim pengguna tidak digunakan.
- Tidak tersedia endpoint publik untuk daftar seluruh pegawai atau arsip data.
- Semua data lengkap hanya tersedia pada halaman/endpoint Administrator yang memerlukan sesi Administrator.

## Catatan data

Tampilan Administrator didasarkan pada dashboard pilihan sebelumnya. Penilaian tingkat kompetensi yang sudah ada tidak diubah. Data Mansoskul pada tampilan pribadi ditampilkan sebagai **27 jawaban aktual** yang dikelompokkan menurut 9 kompetensi, bukan sebagai level resmi yang dihitung ulang.

## Verifikasi fungsional

Telah diuji: tidak dapat mengakses sebelum login; admin dapat melihat 25 pegawai; pegawai A tidak dapat membaca pegawai B melalui URL maupun endpoint admin; pembuatan tautan aktivasi dan aktivasi akun; perubahan status akun; keluar dan pembatalan sesi. Untuk penggunaan resmi, unit TI tetap perlu menguji konfigurasi server dan HTTPS sebelum membuka akses bagi seluruh pegawai.
