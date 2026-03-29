"""
PACT Signer Service
Generates cryptographic receipts for tool calls that cleared Carapace + OVID.
Receipt = SHA-256(policy_hash + action + timestamp) signed with Ed25519.
"""
import json
import hashlib
import time
import uuid
import os
from pathlib import Path
from flask import Flask, request, jsonify
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import base64

app = Flask(__name__)

RECEIPTS_DIR = Path("/receipts")
RECEIPTS_DIR.mkdir(exist_ok=True)

# Generate a signing key at startup (in prod this would be persisted)
_private_key = Ed25519PrivateKey.generate()
_public_key = _private_key.public_key()
_public_key_b64 = base64.b64encode(
    _public_key.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
).decode()

# Genesis policy — committed at startup, immutable for this session
GENESIS_POLICY = {
    "pact_version": "0.1.0",
    "allowed_tools": ["read_file", "search_web"],
    "denied_tools": ["delete_file", "execute_code", "access_credentials"],
    "scope_constraints": {
        "data_sensitivity": "public_only"
    },
    "escalation_policy": {
        "on_constraint_violation": "abort_and_log"
    }
}

POLICY_HASH = hashlib.sha256(
    json.dumps(GENESIS_POLICY, sort_keys=True).encode()
).hexdigest()

print(f"[PACT] Genesis policy committed. hash=sha256:{POLICY_HASH[:16]}...")
print(f"[PACT] Signing key ready. pubkey={_public_key_b64[:24]}...")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "policy_hash": f"sha256:{POLICY_HASH}"})


@app.get("/policy")
def get_policy():
    return jsonify({"policy": GENESIS_POLICY, "policy_hash": f"sha256:{POLICY_HASH}"})


@app.post("/receipt")
def generate_receipt():
    """
    Generate a PACT receipt for an allowed tool call.
    Body: {
        agent_id: str,
        tool: str,
        params: dict,
        carapace_verdict: dict,   # from Carapace /check
        ovid_jwt: str             # agent's OVID
    }
    """
    data = request.json
    agent_id = data.get("agent_id", "unknown")
    tool = data.get("tool")
    params = data.get("params", {})
    carapace_verdict = data.get("carapace_verdict", {})

    if not carapace_verdict.get("allowed"):
        return jsonify({"error": "Cannot issue receipt for a denied action"}), 400

    if tool not in GENESIS_POLICY["allowed_tools"]:
        return jsonify({"error": f"Tool '{tool}' not in committed policy"}), 400

    action_id = str(uuid.uuid4())
    timestamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    # The statement we're proving: tool ∈ allowed_tools ∧ policy_hash matches genesis
    statement = f"tool={tool} ∈ policy.allowed_tools AND policy_hash=sha256:{POLICY_HASH}"

    # Commitment: hash of (policy_hash + action + timestamp)
    commitment_input = f"{POLICY_HASH}:{tool}:{action_id}:{timestamp}"
    commitment = hashlib.sha256(commitment_input.encode()).hexdigest()

    # Sign the commitment with our Ed25519 key
    signature = _private_key.sign(commitment.encode())
    signature_b64 = base64.b64encode(signature).decode()

    receipt = {
        "receipt_version": "0.1.0",
        "agent_id": agent_id,
        "policy_hash": f"sha256:{POLICY_HASH}",
        "action_id": action_id,
        "timestamp": timestamp,
        "tool_called": tool,
        "proof": {
            "type": "sha256_commitment",
            "statement": statement,
            "commitment": f"sha256:{commitment}",
            "signature": signature_b64,
            "verifier_key": _public_key_b64
        },
        "carapace_verdict": carapace_verdict.get("verdict"),
        "note": "v0.1 — hash commitment. v0.3 target: ZK membership proof."
    }

    # Persist receipt
    receipt_path = RECEIPTS_DIR / f"{action_id}.json"
    receipt_path.write_text(json.dumps(receipt, indent=2))
    print(f"[PACT] Receipt issued. agent={agent_id} tool={tool} action={action_id}")

    return jsonify(receipt)


@app.get("/receipts")
def list_receipts():
    receipts = []
    for f in sorted(RECEIPTS_DIR.glob("*.json")):
        receipts.append(json.loads(f.read_text()))
    return jsonify({"count": len(receipts), "receipts": receipts})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=3003)
