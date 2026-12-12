"""SOLVA Agent API x402 client example (Python, stdlib only).

Dual-version challenge handling:
  - v1: JSON body {"x402Version":1,"accepts":[...]}
  - v2: PAYMENT-REQUIRED header, base64 JSON {"x402Version":2,...}
Payment: sign an EIP-3009 transferWithAuthorization for USDC on Base and
retry with X-PAYMENT (v1) or PAYMENT-SIGNATURE (v2) header carrying the
base64 payment payload. Do NOT send a direct on-chain transfer.
Settlement happens server-side only after the paid work succeeds.

No keys are included in this repo. Your payer key, if you use one, comes
from your own environment (SOLVA_PAYER_PRIVATE_KEY) and never leaves your
machine. Signing is a callback so you can plug in eth_account, a hardware
wallet, or an agent wallet framework. This example never pays by itself:
without a signer it raises PaymentRequired with the parsed challenge.
"""
import base64, json, os, urllib.request, urllib.error, uuid

BASE_URL = os.environ.get("SOLVA_API_BASE", "https://jesse-ai.onrender.com")

class PaymentRequired(Exception):
    def __init__(self, challenge_v1, challenge_v2):
        super().__init__("x402 payment required")
        self.v1, self.v2 = challenge_v1, challenge_v2
    @property
    def accepts(self):
        return (self.v2 or self.v1 or {}).get("accepts", [])

class SolvaError(Exception):
    def __init__(self, status, body):
        super().__init__(f"HTTP {status}: {body}")
        self.status, self.body = status, body

def _request(method, url, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
        headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, dict(r.headers), json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        raw = e.read() or b"{}"
        try: parsed = json.loads(raw)
        except Exception: parsed = {"error": raw.decode(errors="replace")}
        return e.code, dict(e.headers), parsed

def parse_challenge(headers, body):
    """Return (v1_body_challenge, v2_header_challenge)."""
    v1 = body if isinstance(body, dict) and body.get("x402Version") == 1 else None
    v2 = None
    hdr = headers.get("Payment-Required") or headers.get("PAYMENT-REQUIRED") or headers.get("payment-required")
    if hdr:
        v2 = json.loads(base64.b64decode(hdr))
    return v1, v2

def discovery(base=BASE_URL):
    """Fetch the OpenAPI discovery document (free)."""
    status, _, body = _request("GET", base + "/openapi.json")
    if status != 200: raise SolvaError(status, body)
    return body

def well_known(base=BASE_URL):
    status, _, body = _request("GET", base + "/.well-known/x402")
    if status != 200: raise SolvaError(status, body)
    return body

def call_paid(path, payload, signer=None, base=BASE_URL, idempotency_key=None):
    """POST a paid service. signer(accepts_entry) -> (header_name, header_value)
    where header is X-PAYMENT or PAYMENT-SIGNATURE with base64 payload.
    Without signer, raises PaymentRequired (unpaid proof / dry run).
    Validation errors (422) arrive before any payment step and never charge.
    """
    headers = {"Idempotency-Key": idempotency_key or str(uuid.uuid4())}
    status, hdrs, body = _request("POST", base + path, payload, headers)
    if status == 200: return body
    if status != 402: raise SolvaError(status, body)
    v1, v2 = parse_challenge(hdrs, body)
    if signer is None: raise PaymentRequired(v1, v2)
    accepts = (v2 or v1)["accepts"][0]
    name, value = signer(accepts)
    status, hdrs, body = _request("POST", base + path, payload, {**headers, name: value})
    if status != 200: raise SolvaError(status, body)
    return body

def receipt_lookup(payer, nonce, base=BASE_URL):
    """Free receipt lookup by payer address + authorization nonce.
    Records kept 7 days in-process; durable proof is the settlement
    transaction and the ledger seal. Result payloads are never re-served."""
    status, _, body = _request("POST", base + "/agent/receipts/lookup",
                               {"payer": payer, "nonce": nonce})
    if status != 200: raise SolvaError(status, body)
    return body

def env_signer():
    """Example signer factory: reads SOLVA_PAYER_PRIVATE_KEY from env and
    uses eth_account if installed. Returns None if not configured.
    Implement EIP-3009 signing with your wallet library of choice; the
    authorization fields come from the accepts entry (asset, payTo,
    amount/maxAmountRequired, network, extra name/version)."""
    if not os.environ.get("SOLVA_PAYER_PRIVATE_KEY"):
        return None
    raise NotImplementedError(
        "Plug in your wallet library's EIP-3009 signer here. "
        "Never commit a private key; env-only, your machine only.")

if __name__ == "__main__":
    doc = discovery()
    print(doc["info"]["title"], doc["info"]["version"], len(doc["paths"]), "paths")
    try:
        call_paid("/agent/ledger/seal", {"data": "example record"})
    except PaymentRequired as p:
        a = p.accepts[0]
        print("402 challenge:", a["scheme"], a["network"],
              a.get("amount") or a.get("maxAmountRequired"), "atomic USDC to", a["payTo"])
        print("Unpaid dry run complete. No payment sent.")
