// SOLVA Agent API x402 client example (Node 18+, no dependencies).
// Dual-version: v1 challenge in JSON body, v2 in PAYMENT-REQUIRED header
// (base64 JSON). Sign an EIP-3009 authorization for USDC on Base and retry
// with X-PAYMENT (v1) or PAYMENT-SIGNATURE (v2). Never send a direct
// on-chain transfer. Settlement only after paid work succeeds.
// No keys included. Payer key: your env only (SOLVA_PAYER_PRIVATE_KEY),
// signer is a callback for viem/ethers/agent-wallet frameworks.
const BASE = process.env.SOLVA_API_BASE || "https://jesse-ai.onrender.com";

export class PaymentRequired extends Error {
  constructor(v1, v2) { super("x402 payment required"); this.v1 = v1; this.v2 = v2; }
  get accepts() { return (this.v2 || this.v1 || {}).accepts || []; }
}
export class SolvaError extends Error {
  constructor(status, body) { super(`HTTP ${status}`); this.status = status; this.body = body; }
}
async function req(method, url, body, headers = {}) {
  const r = await fetch(url, { method, headers: { "Content-Type": "application/json", ...headers },
    body: body === undefined ? undefined : JSON.stringify(body) });
  const text = await r.text();
  let parsed; try { parsed = JSON.parse(text || "{}"); } catch { parsed = { error: text }; }
  return { status: r.status, headers: r.headers, body: parsed };
}
export function parseChallenge(headers, body) {
  const v1 = body && body.x402Version === 1 ? body : null;
  const hdr = headers.get("payment-required");
  const v2 = hdr ? JSON.parse(Buffer.from(hdr, "base64").toString()) : null;
  return { v1, v2 };
}
export async function discovery(base = BASE) {
  const { status, body } = await req("GET", base + "/openapi.json");
  if (status !== 200) throw new SolvaError(status, body);
  return body;
}
export async function callPaid(path, payload, { signer = null, base = BASE, idempotencyKey } = {}) {
  const headers = { "Idempotency-Key": idempotencyKey || crypto.randomUUID() };
  let r = await req("POST", base + path, payload, headers);
  if (r.status === 200) return r.body;
  if (r.status !== 402) throw new SolvaError(r.status, r.body); // 422 validation: never charged
  const { v1, v2 } = parseChallenge(r.headers, r.body);
  if (!signer) throw new PaymentRequired(v1, v2);
  const accepts = (v2 || v1).accepts[0];
  const [name, value] = await signer(accepts); // ["PAYMENT-SIGNATURE", base64Payload]
  r = await req("POST", base + path, payload, { ...headers, [name]: value });
  if (r.status !== 200) throw new SolvaError(r.status, r.body);
  return r.body;
}
export async function receiptLookup(payer, nonce, base = BASE) {
  const { status, body } = await req("POST", base + "/agent/receipts/lookup", { payer, nonce });
  if (status !== 200) throw new SolvaError(status, body);
  return body;
}
if (import.meta.url === `file://${process.argv[1]}`) {
  const doc = await discovery();
  console.log(doc.info.title, doc.info.version, Object.keys(doc.paths).length, "paths");
  try { await callPaid("/agent/ledger/seal", { data: "example record" }); }
  catch (e) {
    if (e instanceof PaymentRequired) {
      const a = e.accepts[0];
      console.log("402 challenge:", a.scheme, a.network, a.amount || a.maxAmountRequired, "atomic USDC to", a.payTo);
      console.log("Unpaid dry run complete. No payment sent.");
    } else throw e;
  }
}
