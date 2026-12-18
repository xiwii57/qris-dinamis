// Vercel Serverless Function: /api/health
// Untuk uptime monitoring & debugging.
export default async function handler(req, res) {
  return res.status(200).json({
    status: 'ok',
    timestamp: new Date().toISOString(),
    midtrans_key_set: !!process.env.MIDTRANS_SERVER_KEY,
    ntfy_topic_set: !!process.env.NTFY_TOPIC,
    webhook_auth_token_set: !!process.env.WEBHOOK_AUTH_TOKEN,
  });
}