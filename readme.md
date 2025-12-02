# Sistem Presensi Berbasis Face Recognition

Proyek ini merupakan sebuah sistem presensi yang menggunakan konsep _face recognition_. Sistem ini menangkap wajah pegawai sebagai bukti kehadiran.

Proyek ini bertujuan untuk mengembangkan sistem _Face Recognition_ yang akan terintegrasi dengan sistem presensi yang sudah ada, sehingga memungkinkan pencatatan kehadiran pegawai secara otomatis saat wajah mereka terdeteksi.

<div id="tabel-konten">
    <h2> Tabel konten </h2>
    <ul>
        <li>
            <a href="#Instalasi">Panduan Instalasi</a>
        </li>
        <li>
            <a href="#Penggunaan">Panduan Pengguaan</a>
        </li>
        <li>
            <a href="#Model">Pembangunan Model</a>
        </li>
    </ul>
</div>

<div id="Instalasi">
    <h2>
        <a href="#tabel-konten">Panduan Instalasi</a>
    </h2>
</div>

Hal yang perlu dipersiapkan:

1. Python versi 3.10–3.11. [Cara Memasang Python](https://wiki.python.org/moin/BeginnersGuide/Download)
2. MySQL 8, _import_ basis data dari direktori `db`
3. Gunakan XAMPP/Laragon/WAMP untuk menjalankan MySQL

Langkah cepat menyiapkan environment:

1. Buka terminal di direktori proyek
2. Jalankan `powershell -ExecutionPolicy Bypass -File .\setup.ps1`
   - Membuat virtual environment `.venv`
   - Menginstal dependensi dari `requirements.txt` (menggunakan `tensorflow-cpu` agar stabil di Windows)
3. Setelah selesai, jalankan aplikasi dengan `powershell -ExecutionPolicy Bypass -File .\start.ps1`

<div id="Penggunaan">
    <h2>
        <a href="#tabel-konten">Panduan Penggunaan</a>
    </h2>
</div>

1. Buka terminal
2. Jalankan `powershell -ExecutionPolicy Bypass -File .\start.ps1`
3. Akses `http://localhost:5000` atau `http://127.0.0.1:5000`
4. Presensi dapat dilakukan dengan dua cara:
   - Tombol `Presensi` untuk menangkap dari kamera
   - Kartu `Presensi via Upload Foto` untuk unggah gambar wajah
5. Setelah presensi, identitas dan bukti foto akan ditampilkan. Tekan `Presensi Ulang` untuk mencoba lagi
6. Hentikan program dengan `CTRL + C`

### Menambahkan Data Pegawai Baru

1. Ketika program berjalan, klik `Pegawai Baru` di browser
2. Masukan data sesuai kebutuhan dan unggah 7 foto dengan pose berbeda
3. Klik `Submit Pegawai Baru` untuk menyimpan ke basis data dan melatih ulang model secara otomatis menggunakan pipeline baru
4. Setelah selesai, akan tampil pesan `Model Berhasil Diproses`. Klik `Halaman Presensi` untuk kembali

<div id="Model">
    <h2>
        <a href="#tabel-konten">Pembangunan Model</a>
    </h2>
</div>

Pada sistem ini, tersedia pipeline model _Face Recognition_ yang lebih stabil berbasis transfer learning:

- Notebook: `new model.ipynb` (augmentasi kuat, cropping wajah, fine-tuning MobileNetV2)
- Pipeline kode: `pipeline/new_pipeline.py` dengan fungsi `new_data_mobilenet()`
- Model tersimpan di `model/Model_Face_Recognition.h5` dan pemetaan kelas di `model/class_indices.json`

Untuk melatih model secara manual dari kode:

1. Aktifkan environment: `.\.venv\Scripts\Activate.ps1`
2. Jalankan Python:
   - `python -c "from pipeline.new_pipeline import new_data_mobilenet; print(new_data_mobilenet())"`
3. Setelah selesai, jalankan aplikasi: `powershell -ExecutionPolicy Bypass -File .\start.ps1`

## Evidence

Berikut beberapa tangkapan layar tampilan aplikasi ini. Gambar berada di folder `evidence`.

<table>
  <tr>
    <td>
      <table>
        <tr>
          <td align="center"><img src="evidence/docs_1.png" alt="Tampilan 1" width="350" /></td>
        </tr>
        <tr>
          <td align="center">Halaman Presensi (Kamera)</td>
        </tr>
      </table>
    </td>
    <td>
      <table>
        <tr>
          <td align="center"><img src="evidence/docs_2.png" alt="Tampilan 2" width="350" /></td>
        </tr>
        <tr>
          <td align="center">Presensi via Upload Foto</td>
        </tr>
      </table>
    </td>
  </tr>
  <tr>
    <td colspan="2">
      <table width="100%">
        <tr>
          <td align="center"><img src="evidence/docs_3.png" alt="Tampilan 3" width="500" /></td>
        </tr>
        <tr>
          <td align="center">Halaman Hasil Presensi</td>
        </tr>
      </table>
    </td>
  </tr>
</table>
