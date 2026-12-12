# Security

- Never commit a payer private key. Env-only, your machine only.
- The API never asks for your key or seed — only a signed EIP-3009
  authorization for the exact quoted amount. Any site asking for a seed
  phrase in SOLVA's name is a phish.
- Verify the challenge: asset is USDC on Base, amount matches the
  discovery price, payTo matches the discovery document.
- Report vulnerabilities privately to the contact in the discovery
  document. Do not open public issues with exploit detail.
