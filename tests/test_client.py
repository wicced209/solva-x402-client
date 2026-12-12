import base64, json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "python"))
from solva_x402_client import parse_challenge, PaymentRequired

def test_dual_version_parse():
    v2 = {"x402Version": 2, "accepts": [{"scheme": "exact", "network": "eip155:8453",
          "amount": "20000", "asset": "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
          "payTo": "0x42cF14893dE5aE59799043bE8032428FdFFB4452"}]}
    hdr = base64.b64encode(json.dumps(v2).encode()).decode()
    v1body = {"x402Version": 1, "accepts": [{"scheme": "exact", "network": "base",
              "maxAmountRequired": "20000"}]}
    v1, parsed_v2 = parse_challenge({"payment-required": hdr}, v1body)
    assert v1["x402Version"] == 1 and parsed_v2["x402Version"] == 2
    p = PaymentRequired(v1, parsed_v2)
    assert p.accepts[0]["amount"] == "20000"

def test_v1_only():
    v1, v2 = parse_challenge({}, {"x402Version": 1, "accepts": []})
    assert v1 is not None and v2 is None

def test_no_challenge():
    v1, v2 = parse_challenge({}, {"error": "validation"})
    assert v1 is None and v2 is None

if __name__ == "__main__":
    test_dual_version_parse(); test_v1_only(); test_no_challenge()
    print("3/3 mock tests pass")
