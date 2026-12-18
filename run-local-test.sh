#!/usr/bin/env bash
# Test lokal di laptop — start Vercel dev server di background, lalu bunyi speaker.
# Cocok untuk validasi end-to-end sebelum deploy ke HP Android.
#
# Prasyarat:
#   - Node.js 20+   (https://nodejs.org)
#   - Vercel CLI     : npm i -g vercel
#   - Python 3.11+  dengan: pip install websocket-client gTTS
#   - Audio player   : mpg123 (Linux/Mac) atau ffplay (semua OS)
#
# Cara pakai:
#   cd qris-speaker-midtrans
#   bash run-local-test.sh
#
# Atau step by step manual — lihat README.md bagian "Test Lokal".

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== Cek dependency ==="
command -v node >/dev/null || { echo "❌ Node.js belum install. Install dari https://nodejs.org"; exit 1; }
command -v vercel >/dev/null || { echo "❌ Vercel CLI belum install. Jalankan: npm i -g vercel"; exit 1; }
python3 -c "import websocket" 2>/dev/null || { echo "❌ websocket-client belum install. Jalankan: pip install websocket-client gTTS"; exit 1; }

if [ ! -f vercel/.env.local ]; then
  echo "❌ vercel/.env.local belum ada. Copy dari .env.local.example dan isi dulu."
  echo "   cp vercel/.env.local.example vercel/.env.local"
  echo "   # Edit MIDTRANS_SERVER_KEY & NTFY_TOPIC"
  exit 1
fi

# Load env vars
set -a
source vercel/.env.local
set +a

if [ -z "$NTFY_TOPIC" ]; then
  echo "❌ NTFY_TOPIC belum di-set di vercel/.env.local"
  exit 1
fi

echo ""
echo "=== Topic: $NTFY_TOPIC ==="
echo ""

# Start Vercel dev server di background
echo "🚀 Start Vercel dev server di port 3000..."
vercel dev --listen 3000 --cwd vercel > /tmp/vercel-dev.log 2>&1 &
VERCEL_PID=$!
echo "   PID: $VERCEL_PID"
sleep 8  # tunggu Vercel dev start

# Cek health
echo ""
echo "=== Cek health endpoint ==="
HEALTH=$(curl -s http://localhost:3000/api/health || echo '{"status":"fail"}')
echo "$HEALTH"
if echo "$HEALTH" | grep -q '"status":"ok"'; then
  echo "✅ Vercel dev server jalan"
else
  echo "❌ Vercel dev belum siap. Cek log: /tmp/vercel-dev.log"
  kill $VERCEL_PID 2>/dev/null
  exit 1
fi

# Start listener di background
echo ""
echo "=== Start listener Python (background) ==="
python3 phone/listener.py > /tmp/listener.log 2>&1 &
LISTENER_PID=$!
echo "   PID: $LISTENER_PID"
sleep 3

# Trigger test
echo ""
echo "=== Trigger test endpoint ==="
NOMINAL=${1:-25000}
echo "Bunyikan test nominal Rp $NOMINAL..."
curl -s "http://localhost:3000/api/test?nominal=$NOMINAL"
echo ""
echo ""
echo "🎧 Tunggu 3-5 detik, speaker laptop harus bunyi..."
echo "   Kalau bunyi → setup aman, lanjut ke deploy Vercel + HP Android"
echo "   Kalau gak bunyi → cek /tmp/listener.log & /tmp/vercel-dev.log"
sleep 8

# Cleanup
echo ""
echo "=== Cleanup ==="
kill $VERCEL_PID 2>/dev/null
kill $LISTENER_PID 2>/dev/null
echo "✅ Selesai. Vercel dev & listener dimatikan."
