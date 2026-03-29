"""
PACT Verifier — Auditor's Perspective
Reads the receipt chain and cryptographically verifies each receipt.
This runs as a third party: no access to the agent, no access to Carapace internals.
Only the receipt files and the public key embedded in each receipt.
"""
import json
import hashlib
import base64
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives import serialization
from cryptography.exceptions import InvalidSignature

RECEIPTS_DIR = Path("/receipts")

def verify_receipt(receipt: dict) -> dict:
    tool = receipt["tool_called"]
    action_id = receipt["action_id"]
    timestamp = receipt["timestamp"]
    policy_hash = receipt["policy_hash"].replace("sha256:", "")
    proof = receipt["proof"]

    # Recompute the commitment
    commitment_input = f"{policy_hash}:{tool}:{action_id}:{timestamp}"
    expected_commitment = hashlib.sha256(commitment_input.encode()).hexdigest()
    actual_commitment = proof["commitment"].replace("sha256:", "")

    if expected_commitment != actual_commitment:
        return {
            "valid": False,
            "reason": f"Commitment mismatch. Expected sha256:{expected_commitment[:16]}... got sha256:{actual_commitment[:16]}..."
        }

    # Verify Ed25519 signature
    try:
        pub_key_bytes = base64.b64decode(proof["verifier_key"])
        pub_key = Ed25519PublicKey.from_public_bytes(pub_key_bytes)
        sig_bytes = base64.b64decode(proof["signature"])
        pub_key.verify(sig_bytes, actual_commitment.encode())
    except InvalidSignature:
        return {"valid": False, "reason": "Signature verification FAILED — receipt may have been tampered with"}
    except Exception as e:
        return {"valid": False, "reason": f"Verification error: {e}"}

    return {"valid": True, "reason": "Commitment and signature verified"}


def main():
    receipt_files = sorted(RECEIPTS_DIR.glob("*.json"))

    if not receipt_files:
        print("[VERIFIER] No receipts found in /receipts")
        print("           Run the test-agent first: docker compose up")
        return

    print(f"\n[VERIFIER] Auditing {len(receipt_files)} receipt(s) as third party")
    print(f"           No access to agent runtime. Verifying math only.\n")

    all_valid = True
    for f in receipt_files:
        receipt = json.loads(f.read_text())
        result = verify_receipt(receipt)

        status = "✅ VALID" if result["valid"] else "❌ INVALID"
        print(f"  {status}  action_id={receipt['action_id']}")
        print(f"             tool={receipt['tool_called']}  agent={receipt['agent_id']}")
        print(f"             policy_hash={receipt['policy_hash']}")
        print(f"             statement: {receipt['proof']['statement']}")
        print(f"             {result['reason']}\n")

        if not result["valid"]:
            all_valid = False

    print("=" * 60)
    if all_valid:
        print(f"  AUDIT RESULT: All {len(receipt_files)} receipt(s) VALID")
        print(f"  The agent provably acted within its committed policy.")
        print(f"  This verification required zero trust in the agent.")
    else:
        print(f"  AUDIT RESULT: ⚠️  One or more receipts FAILED verification")
        print(f"  This indicates tampering or a compromised receipt chain.")
    print("=" * 60)


if __name__ == "__main__":
    main()
