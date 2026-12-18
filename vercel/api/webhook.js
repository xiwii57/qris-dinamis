// Vercel Serverless Function: /api/webhook
// Menerima notifikasi Midtrans, verifikasi signature, teruskan ke ntfy.sh
//
// Set env vars di Vercel dashboard:
//   MIDTRANS_SERVER_KEY  = Server Key dari Midtrans (Settings > Access Key)
//   NTFY_TOPIC           = topik unik kamu
//   WEBHOOK_AUTH_TOKEN   = (opsional) token rahasia untuk /api/test endpoint

import crypto from 'crypto';

const SERVER_KEY = process.env.MIDTRANS_SERVER_KEY || '';
const NTFY_TOPIC = process.env.NTFY_TOPIC || '';

// === Rate limiting in-memory (per-instance, sederhana) ===
const requestTimestamps = new Map();
const RATE_LIMIT_WINDOW_MS = 60_000; // 1 menit
const RATE_LIMIT_MAX = 30; // max 30 request per IP per menit

function isRateLimited(ip) {
  const now = Date.now();
  const arr = requestTimestamps.get(ip) || [];
  const recent = arr.filter(t => now - t < RATE_LIMIT_WINDOW_MS);
  if (recent.length >= RATE_LIMIT_MAX) return true;
  recent.push(now);
  requestTimestamps.set(ip, recent);
  return false;
}

function formatRupiah(amount) {
  return Number(amount).toLocaleString('id-ID');
}

export default async function handler(req, res) {
  // === 0. Rate limit check (basic anti-spam) ===
  const clientIp = req.headers['x-forwarded-for']?.split(',')[0] || req.socket?.remoteAddress || 'unknown';
  if (isRateLimited(clientIp)) {
    console.log(`🚫 Rate limit exceeded for ${clientIp}`);
    return res.status(429).json({ error: 'Too many requests' });
  }

  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed, use POST' });
  }

  if (!NTFY_TOPIC) {
    return res.status(500).json({ error: 'NTFY_TOPIC env var not set' });
  }

  const body = req.body || {};
  const orderId = String(body.order_id || '');
  const statusCode = String(body.status_code || '');
  const grossAmount = String(body.gross_amount || '0');
  const signature = String(body.signature_key || '');
  const txStatus = String(body.transaction_status || '');

  // === 1. Verifikasi signature (wajib!) ===
  if (SERVER_KEY) {
    const raw = orderId + statusCode + grossAmount + SERVER_KEY;
    const expected = crypto.createHash('sha512').update(raw).digest('hex');
    if (signature !== expected) {
      console.log('❌ Signature mismatch for', orderId);
      return res.status(401).json({ error: 'invalid signature' });
    }
  } else {
    console.log('⚠️ MIDTRANS_SERVER_KEY not set, skipping verification (DEV mode)');
  }

  // === 2. Hanya settlement/capture = uang masuk ===
  if (!['settlement', 'capture'].includes(txStatus)) {
    console.log(`ℹ️ Ignored status: ${txStatus} for ${orderId}`);
    return res.status(200).json({ ok: true, skipped: txStatus });
  }

  const fraud = body.fraud_status;
  if (fraud && fraud !== 'accept') {
    console.log(`⚠️ Fraud status: ${fraud} for ${orderId}, skipping`);
    return res.status(200).json({ ok: true, skipped: 'fraud' });
  }

  // === 3. Validasi nominal (anti pesan palsu nominal jutaan) ===
  const amountInt = Math.round(parseFloat(grossAmount) || 0);
  if (amountInt <= 0 || amountInt > 100_000_000) {
    console.log(`⚠️ Suspicious amount: ${amountInt} for ${orderId}, skipping`);
    return res.status(200).json({ ok: true, skipped: 'suspicious_amount' });
  }

  // === 4. Format pesan & kirim ke ntfy ===
  const text = `Pembayaran masuk sebesar Rp ${formatRupiah(amountInt)}`;

  const payload = {
    topic: NTFY_TOPIC,
    message: text,
    title: 'QRIS Speaker',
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
      console.log('ntfy publish failed:', r.status, await r.text());
    }
  } catch (e) {
    console.error('ntfy publish error:', e.message);
  }

  console.log(`✅ Forwarded: ${orderId} -> ${text}`);
  return res.status(200).json({
    ok: true,
    order_id: orderId,
    amount: amountInt,
    text,
  });
}

export const config = {
  api: {
    bodyParser: { sizeLimit: '1mb' },
  },
};