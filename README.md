
Alur SiagaSense AI 🛡️
Gambaran Umum
SiagaSense AI adalah sistem peringatan dini bencana berbasis web yang menggabungkan data real-time, AI chatbot, dan peta evakuasi otomatis untuk membantu masyarakat Indonesia menghadapi bencana alam.

Alur Utama
1. Buka Aplikasi

GPS otomatis mendeteksi lokasi pengguna
Sistem langsung cek kondisi wilayah sekitar

2. Pemantauan Otomatis

Tomorrow.io ambil data cuaca real-time akurasi 1km
BMKG cek gempa aktif radius 100km
Jika ada ancaman → notifikasi darurat muncul otomatis

3. Laporan Warga

User ketik kondisi: "ada banjir", "gempa", "longsor", "sunami"
Sistem validasi laporan dengan data cuaca + BMKG
Jika tervalidasi → rute evakuasi otomatis muncul di peta

4. Rute Evakuasi

Sistem scan 8 arah dari lokasi user
Pilih jalur paling aman menjauhi zona bencana
OpenRouteService generate rute jalan nyata
Ditampilkan di peta dengan warna hijau/oranye/merah

5. SiagaBot AI

Powered by Groq Llama 3.3 70B
Tanya panduan darurat, penyebab, pencegahan bencana
Context-aware: tahu lokasi, cuaca, dan bencana aktif
Input teks atau suara


Stack Teknologi
Komponen Teknologi

Frontend : React + Leaflet Maps
Backend  : FastAPI Python
Cuaca Utama    : Tomorrow.io (1km, real-time)
Cuaca Backup  : OpenWeatherMap
Gempa     :  BMKG Real-time
Rute   : OpenRouteService
AI Chatbot   : Groq Llama 3.3 70B
Lokasi   : Nominatim/OpenStreetMap

CARA MENJALANKAN PROJECT

1. Clone repository
2. Install dependency
   npm install
   pip install -r requirements.txt
4. Copy .env.example menjadi .env
5. Isi API KEY di file .env
6. Jalankan project
NOTE :
* File .env, node_modules, dan venv tidak disertakan di repository
* API KEY diperlukan agar fitur berjalan maksimal

