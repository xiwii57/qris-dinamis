# QRIS Speaker MVP — Midtrans + Vercel + ntfy.sh + Termux (Android 14+)

QRIS statis Midtrans → webhook Vercel → push ntfy.sh → HP Android (Termux) → TTS speaker.

> 💡 **Bisa di-test di laptop dulu!** Lihat bagian **[Test Lokal di Laptop](#test-lokal-di-laptop)** di bawah.

## Arsitektur

```
[Pelanggan scan QRIS statis]
    ↓
[Midtrans terima pembayaran 1-3 detik]
    ↓
[Midtrans POST webhook ke https://xxx.vercel.app/api/webhook]
    ↓
[Vercel: verifikasi signature SHA512 + format "Pembayaran Rp X"]
    ↓
[Vercel publish ke ntfy.sh/{topic-unik-kamu}]
    ↓
[HP Android (Termux) subscribe via WebSocket]
    ↓
[gTTS / termux-tts-speak: "Pembayaran masuk sebesar Rp 25.000"]
    ↓
[Speaker HP bunyi 🔊]
```

## Struktur Folder

```
qris-speaker-midtrans/
│
├── vercel/                      ← Deploy ke Vercel (webhook server)
│   ├── api/
│   │   ├── webhook.js           ← Endpoint Midtrans (verifikasi + publish ntfy)
│   │   ├── test.js              ← Test trigger tanpa bayar (DEV only)
│   │   └── health.js            ← Health check / uptime monitoring
│   ├── package.json
│   ├── vercel.json              ← Konfigurasi (memory 128MB, timeout 10s)
│   ├── .env.local.example       ← Template env vars untuk test lokal
│   ├── .gitignore
│   └── README.md
│
├── phone/                       ← Di HP Android (Termux) ATAU di laptop (test)
│   ├── listener.py              ← WebSocket subscriber + TTS (cross-platform)
│   ├── requirements.txt         ← websocket-client, gTTS
│   ├── .gitignore
│   └── README.md
│
├── run-local-test.sh            ← 1-klik test lokal di Mac/Linux
├── run-local-test.bat           ← 1-klik test lokal di Windows
└── README.md                    ← File ini
```

## Teknologi yang Digunakan

### Server (Vercel side)
| Teknologi | Versi | Fungsi |
|---|---|---|
| **Vercel Serverless Functions** | Node.js 20 (built-in) | Endpoint webhook HTTPS |
| **Native Crypto** | Node.js built-in | SHA512 signature verification |
| **Fetch API** | Node.js 20 built-in | POST ke ntfy.sh |
| **ntfy.sh** | Public broker (gratis) | Push notification real-time ke HP |

### HP Android (Termux)
| Teknologi | Versi | Fungsi |
|---|---|---|
| **Termux** | dari F-Droid (0.118+) | Terminal Linux di Android |
| **Python** | 3.11+ | Runtime listener |
| **websocket-client** | 1.7+ | WebSocket ke ntfy.sh |
| **Termux:API app** | dari F-Droid | TTS bawaan Android + wake-lock + notif |
| **termux-tts-speak** | via termux-api pkg | Text-to-Speech Indonesia natural |
| **gTTS** | 2.5+ | Fallback TTS online (Google) |
| **mpg123** | via pkg | MP3 player (fallback gTTS output) |
| **termux-wake-lock** | via termux-api pkg | Anti Android doze kill |

### Midtrans
| Item | Detail |
|---|---|
| QRIS Statis | 1 QR untuk semua nominal, download dari dashboard |
| Webhook | Notification URL di Settings > Configuration |
| Signature | SHA512(order_id + status_code + gross_amount + server_key) |
| Status filter | Hanya `settlement` & `capture` yang trigger speaker |

## Total Biaya MVP

| Komponen | Biaya |
|---|---|
| Vercel (Hobby plan) | Rp 0 — 100k function invocations/bln |
| ntfy.sh (public broker) | Rp 0 — unlimited |
| Midtrans QRIS | ~0.7% per transaksi (standar industri) |
| Termux + Termux:API | Rp 0 — open source |
| HP Android bekas | Rp 0 (pakai punya sendiri) |

**Total fixed cost: Rp 0/bulan** 🎉

## Test Lokal di Laptop

Sebelum deploy ke Vercel & HP Android, kamu bisa test full flow di laptop dulu.
**Aman, tidak butuh HP Android, tidak butuh deploy ke cloud.**

Yang akan diuji:
- ✅ Vercel serverless function jalan lokal (`vercel dev`)
- ✅ Verifikasi signature SHA512 jalan
- ✅ Publish ke ntfy.sh jalan
- ✅ Listener Python jalan di laptop (auto-detect platform: Mac/Linux/Windows)
- ✅ TTS gTTS menghasilkan suara Indonesia
- ✅ Speaker laptop bunyi

### Prasyarat

| Tools | Cara Install |
|---|---|
| Node.js 20+ | https://nodejs.org |
| Vercel CLI | `npm install -g vercel` |
| Python 3.11+ | https://python.org |
| Python deps | `pip install websocket-client gTTS` |
| Audio player | Linux: `sudo apt install mpg123` · Mac: built-in (afplay) · Windows: built-in (PowerShell) |

### Cara 1: 1-Klik (recommended)

**Mac/Linux:**
```bash
cd qris-speaker-midtrans

# 1. Copy & edit env
cp vercel/.env.local.example vercel/.env.local
# Edit vercel/.env.local, isi MIDTRANS_SERVER_KEY & NTFY_TOPIC

# 2. Run!
bash run-local-test.sh
```

**Windows:**
```cmd
cd qris-speaker-midtrans

copy vercel\.env.local.example vercel\.env.local
REM Edit vercel\.env.local, isi MIDTRANS_SERVER_KEY & NTFY_TOPIC

run-local-test.bat
```

Script akan:
1. Start `vercel dev` di port 3000 (background)
2. Start listener Python di background
3. Trigger `/api/test?nominal=25000`
4. Speaker laptop harus bunyi 🔊
5. Cleanup otomatis

### Cara 2: Step by Step Manual (3 terminal windows)

**Terminal 1 — Vercel dev:**
```bash
cd vercel
cp .env.local.example .env.local
# Edit .env.local: isi MIDTRANS_SERVER_KEY & NTFY_TOPIC
vercel dev --listen 3000
```

**Terminal 2 — Listener Python:**
```bash
cd phone
export NTFY_TOPIC="qris-warung-anda-7f3a9c1e8b2d4e6a"  # samakan dengan di .env.local
python listener.py
```

**Terminal 3 — Trigger test:**
```bash
# Test 1: panggil endpoint /api/test
curl "http://localhost:3000/api/test?nominal=25000"

# Test 2: langsung ke ntfy (skip Vercel, untuk isolasi masalah)
curl -H "Tags: money,oid:TEST-001" \
  -d "Pembayaran masuk sebesar Rp 5.000" \
  https://ntfy.sh/qris-warung-anda-7f3a9c1e8b2d4e6a

# Test 3: simulasi webhook Midtrans lengkap dengan signature
# (ganti dengan signature yang benar-benar dihitung dari server_key kamu)
curl -X POST http://localhost:3000/api/webhook \
  -H "Content-Type: application/json" \
  -d '{
    "order_id": "TEST-002",
    "status_code": "200",
    "gross_amount": "15000.00",
    "transaction_status": "settlement",
    "fraud_status": "accept",
    "signature_key": "SIGNATURE_HERE"
  }'
```

### Cara 3: Web ntfy (visualisasi tanpa coding sama sekali)

Buka browser → https://ntfy.sh/qris-warung-anda-7f3a9c1e8b2d4e6a

Subscribe ke topik kamu, lalu jalankan Vercel dev + trigger test. Pesan akan
muncul di web ntfy, sangat berguna buat debugging "apakah publish-nya sampai?".

### Yang Aman Test Lokal vs Yang Tidak

| Test | Lokal | Catatan |
|---|---|---|
| Vercel webhook endpoint | ✅ Aman | `vercel dev` bisa baca env dari `.env.local` |
| Signature verification | ✅ Aman | Pakai SHA512 native Node.js |
| Publish ke ntfy.sh | ✅ Aman | Hanya butuh internet keluar |
| Listener WebSocket | ✅ Aman | Python cross-platform |
| TTS gTTS | ✅ Aman | Online, kualitas natural |
| Speaker bunyi | ✅ Aman | Pakai audio player built-in OS |
| Midtrans webhook masuk | ⚠️ Tidak bisa | Butuh URL publik HTTPS. Test dengan curl manual |
| QRIS statis bayar asli | ❌ Tidak bisa | Butuh URL publik di Midtrans dashboard |

> Untuk test **end-to-end Midtrans → Vercel production → ntfy → HP**, deploy
> Vercel dulu ke cloud, baru bisa scan QRIS + bayar asli.

## Quick Start (15 menit)

### Step 1: Pilih NTFY_TOPIC (topik unik)

Buat string random panjang. Contoh:
```
qris-warung-budi-7f3a9c1e8b2d4e6a
```

Jangan pakai yang gampang ditebak (misal `qris-warung`). Siapa pun yg tahu
topik bisa publish/subscribe ke topik itu.

### Step 2: Deploy ke Vercel

**Opsi A — via GitHub (recommended):**
1. Push folder `vercel/` ke GitHub repo baru
2. Buka https://vercel.com → New Project → Import repo
3. Tunggu deploy selesai

**Opsi B — via Vercel CLI:**
```bash
npm i -g vercel
cd vercel
vercel          # pertama kali, jawab pertanyaan setup
vercel --prod   # deploy ke production
```

Setelah deploy, set env vars di **Vercel dashboard → Settings → Environment Variables**:

| Key | Value |
|---|---|
| `MIDTRANS_SERVER_KEY` | Server Key dari Midtrans Dashboard > Settings > Access Key |
| `NTFY_TOPIC` | topik unik kamu dari Step 1 |

Setelah set env vars, **deploy ulang** supaya env vars kebaca.

### Step 3: Test Vercel webhook

Buka di browser:
```
https://your-app.vercel.app/api/health
```
Harus balas:
```json
{"status":"ok","midtrans_key_set":true,"ntfy_topic_set":true}
```

Jika `midtrans_key_set: false`, env vars belum ke-set atau belum redeploy.

### Step 4: Setup Midtrans webhook

1. Login Midtrans Dashboard (https://dashboard.midtrans.com)
2. Settings → Configuration → Notification URL
3. Isi: `https://your-app.vercel.app/api/webhook`
4. Save

### Step 5: Download QRIS Statis

1. Midtrans Dashboard → Payment → QRIS
2. Aktifkan (kalau belum)
3. Download QR statis (PNG)
4. Print, tempel di meja warung

### Step 6: Setup Termux di HP Android 14+

> ⚠️ **Penting untuk Android 14+**: Jangan install Termux dari Play Store (versi lama & broken).
> Install dari **F-Droid** atau dari **GitHub release Termux resmi**.

```bash
# 1. Install Termux dari F-Droid:
#    https://f-droid.org/packages/com.termux/
#
# 2. Install Termux:API app dari F-Droid (untuk TTS bawaan Android):
#    https://f-droid.org/packages/com.termux.api/

# 3. Buka Termux, jalankan:
pkg update -y && pkg upgrade -y
pkg install python mpg123 termux-api git
pip install --upgrade pip
pip install websocket-client gTTS

# 4. Copy listener.py ke Termux (bisa git clone atau copy manual via curl/wget)
#    Misal disimpan di ~/qris-speaker/listener.py
mkdir -p ~/qris-speaker
cd ~/qris-speaker
# ... taruh listener.py di sini

# 5. Set topic (HARUS SAMA dengan di Vercel)
export NTFY_TOPIC="qris-warung-budi-7f3a9c1e8b2d4e6a"

# 6. Jalan!
python listener.py
```

### Step 7: Test end-to-end

**Test 1 — via endpoint /api/test (gampang):**
```
Buka browser: https://your-app.vercel.app/api/test?nominal=25000
```
HP harus bunyi dalam 1-3 detik: 🔊 "Test pembayaran masuk sebesar Rp 25.000"

**Test 2 — via curl langsung ke ntfy (skip Vercel):**
```bash
curl -H "Tags: money,oid:TEST-001" \
  -d "Pembayaran masuk sebesar Rp 5.000" \
  https://ntfy.sh/qris-warung-budi-7f3a9c1e8b2d4e6a
```

**Test 3 — transaksi QRIS asli:**
- Scan QRIS pakai GoPay/OVO/Dana
- Bayar Rp 1.000 (paling murah buat test)
- Tunggu 1-3 detik
- HP bunyi 🔊 "Pembayaran masuk sebesar Rp 1.000"

## Catatan Penting untuk Android 14+

Android 14+ sangat agresif meng-kill background process. Setup ini udah include:

✅ **termux-wake-lock** di-acquire otomatis saat listener jalan
✅ **WebSocket ping 20 detik** (lebih cepat dari timeout doze)
✅ **Auto-reconnect exponential backoff** (3s → 60s)
✅ **Termux:API notification** untuk status listener

### Tambahan setting manual di Android 14+ (WAJIB):

1. **Settings → Apps → Termux → Battery → Unrestricted**
   (Jangan pakai "Optimized" — Android akan kill setelah beberapa menit)

2. **Settings → Apps → Termux → Notifications → Allow**
   - Enable "Foreground service" notification
   - Disable battery optimization untuk Termux

3. **Termux notification persistence:**
   ```bash
   # Di Termux, set sebagai foreground service
   echo "foreground-service=ok" >> ~/.termux/termux.properties
   ```
   Restart Termux setelahnya.

4. **Jangan swipe-up Termux dari recent apps**
   - Swipe-up = kill immediately
   - Back button = minimize (aman)

5. **Optional: gunakan Termux:Boot**
   - Install Termux:Boot dari F-Droid
   - Bikin script `~/.termux/boot/start-speaker.sh`:
   ```bash
   #!/data/data/com.termux/files/usr/bin/sh
   termux-wake-lock
   cd ~/qris-speaker
   export NTFY_TOPIC="qris-warung-budi-7f3a9c1e8b2d4e6a"
   python listener.py >> ~/.qris-speaker/listener.log 2>&1 &
   ```
   - Termux:Boot akan auto-run script ini saat HP nyala

## Troubleshooting

| Masalah | Solusi |
|---|---|
| HP tidak bunyi | Cek `https://your-app.vercel.app/api/health` — `ntfy_topic_set` harus true |
| Bunyi tapi telat >10 detik | Cek koneksi HP, mungkin doze mode aktif. Set battery ke Unrestricted |
| TTS suara aneh | Pakai `termux-tts-speak` (install Termux:API app) — lebih natural |
| WebSocket sering putus | Normal di Android 14+, auto-reconnect akan jalan otomatis |
| Signature mismatch 401 | Cek `MIDTRANS_SERVER_KEY` benar (bukan Client Key) |
| Vercel function timeout | Sudah diset 10s di `vercel.json`. Untuk warung kecil cukup |
| Banyak duplicate bunyi | Mungkin Midtrans retry. Dedup berdasarkan order_id sudah aktif |

## Limitations MVP ini

1. **ntfy.sh public broker** → siapa pun tahu topic bisa kirim palsu. Untuk production: self-host ntfy (gratis, di VPS Rp 50rb/bln)
2. **HP offline → pesan hilang** → ntfy free tier gak persist. Untuk production: pakai ntfy self-hosted dengan SQLite persistence
3. **Vercel cold start ~500ms** → pertama kali setelah idle. Untuk warung dengan transaksi rutin, tidak masalah
4. **Single device per topic** → kalau mau multi-device, mereka share topic yg sama (satu bunyi, semua bunyi)

## Upgrade Path

1. **Speaker lebih keras** → colok speaker aktif Bluetooth/3.5mm
2. **Persistent queue** → Vercel KV (gratis 30k cmd/bln) untuk retry kalau HP offline
3. **Topic private** → self-host ntfy di VPS (tutorial terpisah)
4. **Multi cabang** → topik per cabang: `qris-warung-cabang-A`, `qris-warung-cabang-B`
5. **Log transaksi** → tambah endpoint `/api/log` di Vercel + simpan ke Vercel KV
