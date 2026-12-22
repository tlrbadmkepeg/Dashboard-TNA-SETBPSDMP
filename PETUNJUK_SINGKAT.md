# Dashboard TNA Sekretariat BPSDMP — Pintu Login

Aplikasi ini **bukan file HTML statis**. Untuk membuka halaman login, jalankan server aplikasi sesuai petunjuk.

## Akses Pengguna

| Jenis pengguna | Contoh username yang dibuat saat persiapan | Yang dapat dilihat |
|---|---|---|
| Pimpinan | `admin.pimpinan` | Seluruh data 25 pegawai dan laporan TNA |
| Kepegawaian | `admin.kepegawaian` | Seluruh data 25 pegawai dan pengelolaan akun |
| Pegawai | Username unik berdasarkan nama masing-masing | Hanya hasil TNA dirinya sendiri |

**Tidak ada password bawaan.** Saat pertama kali menyiapkan aplikasi, Administrator membuat password terpisah untuk akun Pimpinan dan Kepegawaian. Password awal pegawai dibuat melalui menu **Manajemen Akun**, ditampilkan hanya satu kali, dan harus diubah pada login pertama.

## Cara mencoba di komputer Windows

1. Ekstrak ZIP pada komputer yang hanya diakses pengelola berwenang.
2. Jalankan `Pertama_Kali_Windows.bat` untuk membuat dua akun Admin.
3. Jalankan `Jalankan_Lokal_Windows.bat`.
4. Buka `http://127.0.0.1:8000` — **halaman login tampil lebih dulu**.
5. Login dengan akun Pimpinan atau Kepegawaian, kemudian aktifkan akun pegawai satu per satu pada menu **Manajemen Akun**.

## Agar login tampil pada tautan Kemendag

Tautan `https://kemend.ag/Dashboard-TNA-SETBPSDMP` **tidak berubah otomatis** ketika ZIP ini dibuat. Pengelola TI harus:

1. Menempatkan aplikasi server ini di hosting internal/HTTPS dan mengaktifkan database persisten.
2. Menguji login Admin serta login pegawai dan memastikan data antarpegawai tidak dapat diakses.
3. **Menonaktifkan akses publik ke dashboard HTML lama** karena data internal yang sebelumnya tertanam di HTML dapat dilihat tanpa login.
4. Memperbarui tujuan shortlink Kemendag agar menuju alamat server baru. Setelah itu pengguna akan dibawa ke halaman login.

Jangan unggah isi ZIP ini ke repositori umum atau folder publik. Berkas `private/people.json` berisi data TNA internal pegawai.

Untuk petunjuk pengelola TI yang lebih lengkap lihat `PANDUAN_PENGGUNAAN.md`.
