# Stockwise — Aplikasi Manajemen Inventaris

> **Identitas mahasiswa**  
> Nama: `[Bella Anggun Sapitri]` · NPM: `[2371020061]` · Kelas: `[7C]`  · Klompok kompre: `[5]` 
> Repository GitHub: `[https://github.com/bellaanggunsapitri-png/inventory-management-app/commits/main/]`  
> Video tutorial: `[https://drive.google.com/drive/folders/1j9Grut5WlSxBeRG1nVc3xCHv3KZTKjYu?usp=sharing]`

Stockwise adalah aplikasi web untuk mengelola persediaan barang. Aplikasi ini memiliki dashboard, katalog produk, pencatatan barang masuk/keluar, pencarian/filter, ekspor CSV, REST API JSON, database SQLite, dan Docker.

## Fitur utama

- Dashboard berisi total produk, nilai persediaan, peringatan stok minimum, kategori, komposisi kategori, dan aktivitas terakhir.
- CRUD produk: tambah, edit, hapus, dan lihat daftar produk.
- Pengaturan stok masuk/keluar dengan validasi agar jumlah stok tidak negatif.
- Pencarian berdasarkan nama/SKU/pemasok serta filter kategori dan status restock.
- Ekspor daftar produk ke CSV yang dapat dibuka di Excel.
- Riwayat stok tetap tersimpan meskipun detail produk diubah atau produk dihapus.
- Data tersimpan pada SQLite dan dipertahankan oleh named volume Docker.
- Antarmuka responsif berbahasa Indonesia; data contoh dimasukkan otomatis pada pemakaian pertama.

## Teknologi dan struktur kode

```text
inventory-management-app/
├── app.py                 # route halaman, REST API, validasi, dan akses SQLite
├── models.py              # Product, InventoryProduct, StockMovement (OOP)
├── requirements.txt       # dependensi Flask
├── Dockerfile
├── docker-compose.yml     # aplikasi + volume SQLite
├── templates/index.html   # struktur halaman web
├── static/styles.css      # styling responsif
├── static/app.js          # interaksi UI dan pemanggilan API
└── data/                  # lokasi database lokal; dibuat otomatis
```

### Kaitan dengan materi dan rubrik

- **Dasar pemrograman:** variabel, tipe data, operator, `if/else`, perulangan, fungsi, exception, list, dan dictionary.
- **Struktur data:** tabel/row SQLite untuk data persisten dan `dict` untuk request/response JSON.
- **Encapsulation:** class `Product`, `InventoryProduct`, dan `StockMovement` menjaga atribut internal dengan atribut privat (`__...`) dan menyediakan properti/method.
- **Inheritance:** `InventoryProduct` mewarisi `Product`.
- **Polymorphism:** `InventoryProduct.to_dict()` meng-override `Product.to_dict()` untuk menambahkan informasi stok dan nilai persediaan.
- **API dan error handling:** JSON, validasi server, `try/except`, serta status 400, 404, dan 409. Pesan 500 tidak membuka stack trace.
- **Docker:** Dockerfile untuk image aplikasi; `docker-compose.yml` memasang named volume agar database tidak hilang ketika container dihentikan.

## Menjalankan di Windows dengan Docker Desktop

Pastikan Docker Desktop sudah **Engine running**. Ekstrak folder ini, buka folder `inventory-management-app` di VS Code, lalu pilih **Terminal → New Terminal**. Terminal harus berada di folder yang berisi `Dockerfile` dan `docker-compose.yml`.

Bangun dan jalankan aplikasi:

```powershell
docker compose up --build
```

Tunggu sampai log Flask menunjukkan server berjalan, lalu buka:

- Aplikasi: `http://localhost:5000`
- Cek API: `http://localhost:5000/api/health`

Untuk menghentikan, tekan `Ctrl+C`, kemudian (opsional) jalankan:

```powershell
docker compose down
```

Data SQLite tersimpan pada volume `inventory-management-app_inventory_data` (nama volume Docker Compose dapat diberi awalan sesuai nama folder). `docker compose down` **tidak** menghapus data. Perintah berikut menghapus volume beserta data secara permanen, jadi jangan gunakan kecuali memang ingin mereset data:

```powershell
docker compose down -v
```

## API yang tersedia

| Method | Endpoint | Kegunaan |
|---|---|---|
| `GET` | `/api/health` | Status layanan |
| `GET` | `/api/dashboard` | Ringkasan dashboard |
| `GET` | `/api/categories` | Daftar kategori |
| `GET` | `/api/products?q=kopi&stock=low` | Daftar produk; filter `q`, `category`, `stock` |
| `GET` | `/api/products/<id>` | Detail produk |
| `POST` | `/api/products` | Tambah produk |
| `PUT` | `/api/products/<id>` | Ubah detail produk |
| `DELETE` | `/api/products/<id>` | Hapus produk, riwayatnya dipertahankan |
| `POST` | `/api/products/<id>/adjust-stock` | Catat stok masuk/keluar |
| `GET` | `/api/movements?limit=100` | Riwayat pergerakan stok |
| `GET` | `/api/products/export.csv` | Unduh CSV |

### Contoh request PowerShell

Lihat produk:

```powershell
Invoke-RestMethod -Uri http://localhost:5000/api/products
```

Tambah produk:

```powershell
$body = @{
  sku = "SKU-2001"
  name = "Kardus Pengiriman"
  category = "Kemasan"
  supplier = "Prima Packaging"
  unit = "pcs"
  stock = 20
  min_stock = 5
  price = 3500
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://localhost:5000/api/products `
  -ContentType "application/json" -Body $body
```

Catat 10 unit barang masuk untuk produk ID 1:

```powershell
$body = @{ movement_type = "in"; quantity = 10; note = "Pembelian restock" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://localhost:5000/api/products/1/adjust-stock `
  -ContentType "application/json" -Body $body
```

### Skenario pengujian error untuk demo

- Kirim produk tanpa nama/SKU/kategori → `400 Bad Request`.
- Tambahkan SKU yang sudah ada → `409 Conflict`.
- Buka `/api/products/999999` → `404 Not Found`.
- Catat barang keluar melebihi stok tersedia → `400 Bad Request`.
- Gunakan tombol ekspor CSV untuk membuktikan unduhan file.

## Urutan commit GitHub yang disarankan

Buat repositori **public** terlebih dahulu. Setelah `git init`, stage file per bagian (hindari `git add .` agar riwayat benar-benar bertahap):

1. `git add README.md .gitignore data/.gitkeep` → `docs: add project overview`
2. `git add models.py` → `feat: add inventory domain models and OOP`
3. `git add app.py` → `feat: implement inventory API and SQLite logic`
4. `git add templates/index.html static/styles.css static/app.js` → `feat: build responsive inventory dashboard`
5. `git add Dockerfile docker-compose.yml .dockerignore requirements.txt` → `build: containerize inventory application`

Isi nama, NIM, kelas, repository, dan tautan video di bagian atas README sebelum pengumpulan.

## Rencana video 10–15 menit

1. **Pembukaan (±1 menit):** identitas dan tujuan Stockwise.
2. **Kode dan OOP (4–5 menit):** struktur folder, class `Product`/`InventoryProduct`, inheritance, encapsulation, polymorphism, dan SQLite.
3. **API dan error handling (3–4 menit):** request JSON, tambah produk, stok masuk/keluar, lalu tunjukkan SKU duplikat atau stok keluar berlebih beserta status error.
4. **Docker dan demo (3–4 menit):** jelaskan Dockerfile/Compose, jalankan `docker compose up --build`, buka dashboard, ubah stok, dan tunjukkan data tetap ada setelah container dimulai ulang.
