## Endpoint pointers (updated 2026-12-12)

- **Primary (AWS):** https://18-225-79-249.sslip.io
- Health: https://18-225-79-249.sslip.io/health
- MCP bridge: https://18-225-79-249.sslip.io/mcp
- **Backup (Render):** https://jesse-ai.onrender.com

Use the AWS primary endpoint first; fall back to the Render backup only if AWS is unreachable. Machine-readable pointers are in `endpoints.json`.

# SOLVA x402 client example

Call the [SOLVA Agent API](https://jesse-ai.onrender.com/openapi.json)
paid services from Python or JavaScript over the
[x402 protocol](https://www.x402.org/): USDC on Base, no accounts, no API
keys — the payment is the credential.

## How it works

1. `GET /openapi.json` — free discovery document (also `/.well-known/x402`
   and `/llms.txt` on the API origin).
2. `POST` a paid service. Validation runs first: a bad body gets `422`
   before any payment step and is never charged.
3. An unpaid valid call gets HTTP `402` with a dual-version challenge:
   x402 v1 in the JSON body, v2 in the `PAYMENT-REQUIRED` header
   (base64 JSON).
4. Sign an EIP-3009 `transferWithAuthorization` for the quoted USDC
   amount and retry with `X-PAYMENT` (v1) or `PAYMENT-SIGNATURE` (v2).
   Do not send a direct on-chain transfer.
5. Settlement happens only after the paid work succeeds. Every paid POST
   accepts an `Idempotency-Key` header; retries with the same key/body or
   the same authorization return the stored receipt reference without
   re-running work or re-settling. `POST /agent/receipts/lookup`
   (payer + nonce) is the free receipt lookup.

## Examples

Python (stdlib only):

    python3 python/solva_x402_client.py

JavaScript (Node 18+, no dependencies):

    node js/solva-x402-client.mjs

Both run discovery plus an unpaid dry run and print the parsed 402
challenge. No payment is sent.

## Paying for real

Plug your wallet library into the signer callback (`eth_account`, viem,
ethers, or an agent-wallet framework). Your payer private key comes from
your own environment (`SOLVA_PAYER_PRIVATE_KEY`) on your own machine and
is never included in this repo, never transmitted to the API — only the
signed authorization travels.

## Honest limits

- Example code, not a production SDK. No audit claim.
- Prices are per call in USDC on Base mainnet; there is no testnet
  deployment of the API. The unpaid dry run is the safe trial.
- Pay only for work you actually want done. Do not use this client for
  self-payment, wash volume, or manufactured settlement — fake usage
  helps nobody and misrepresents the service.
- Receipt records are kept 7 days in-process; the durable proof is the
  settlement transaction and the ledger seal in the response.

## License

Apache-2.0. Trademark reserved — see NOTICE. Client example only; no
CRSMCPAI/Jesse AI core source is included or licensed here.
