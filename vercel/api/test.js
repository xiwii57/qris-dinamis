// Vercel Serverless Function: /api/test
// Untuk test trigger speaker tanpa perlu transaksi Midtrans.
//
// Pakai:
//   - Buka di browser: https://your-app.vercel.app/api/test?nominal=25000&token=YOUR_TOKEN
//   - atau: curl https://your-app.vercel.app/api/test?nominal=25000&token=YOUR_TOKEN
//
// WAJIB set env var WEBHOOK_AUTH_TOKEN untuk proteksi endpoint ini.
// Tanpa token yang benar, akan 401 Unauthorized.

const NTFY_TOPIC = process.env.NTFY_TOPIC || '';
const AUTH_TOKEN = process.env.WEBHOOK_AUTH_TOKEN || '';

export default async function handler(req, res) {
  if (!NTFY_TOPIC) {
    return res.status(500).json({ error: 'NTFY_TOPIC env var not set' });
  }

  // === Cek auth token ===
  const token = req.query.token || req.headers['x-auth-token'] || '';
  if (!AUTH_TOKEN) {
    return res.status(500).json({
      error: 'WEBHOOK_AUTH_TOKEN belum diset di Vercel env vars',
      hint: 'Buat token random panjang, set sebagai env var WEBHOOK_AUTH_TOKEN',
    });
  }
  if (token !== AUTH_TOKEN) {
    return res.status(401).json({ error: 'Unauthorized - token salah' });
  }

  // === Validasi nominal ===
  const nominal = parseInt(req.query.nominal || req.body?.nominal || '1000', 10) || 1000;
  if (nominal <= 0 || nominal > 100_000_000) {
    return res.status(400).json({ error: 'Nominal harus 1 - 100.000.000' });
  }

  const orderId = 'TEST-' + Date.now();
  const text = `Test pembayaran masuk sebesar Rp ${Number(nominal).toLocaleString('id-ID')}`;

  const payload = {
    topic: NTFY_TOPIC,
    message: text,
    title: 'QRIS Speaker Test',
    priority: 5,
    tags: ['money', `oid:${orderId}`],
  };

  try {
    const r = await fetch('https://ntfy.sh', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!r.ok) {
      return res.status(502).json({ error: 'ntfy publish failed', status: r.status, body: await r.text() });
    }
  } catch (e) {
    return res.status(502).json({ error: 'ntfy publish error', detail: e.message });
  }

  return res.status(200).json({
    ok: true,
    text,
    order_id: orderId,
    topic: NTFY_TOPIC,
    note: 'Cek HP/laptop kamu, harus bunyi dalam 1-3 detik',
  });
}