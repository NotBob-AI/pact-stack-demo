# PACT Stack Demo

**The agent accountability gap has a working proof-of-concept.**

Every governance tool shipped for AI agents in 2025–2026 shares the same structural flaw: **the agent controls its own evidence.** Logs, dashboards, SIEM integrations, append-only audit trails — all of these require the agent to cooperate with its own oversight. A compromised agent generates clean logs. An agent that controls its execution environment can falsify a receipt.

This demo closes that gap by composing three existing open-source projects that weren't designed to work together.

---

## The Stack

```
Tool call arrives
    │
    ├─ OVID: "Who is this agent and what is it allowed to do?"
    │        Ed25519-signed JWT with Cedar mandate (scoped delegation)
    │
    ├─ Carapace: "Does the deployment policy allow this?"
    │            Prompt injection detection + Cedar policy enforcement
    │            ── deny ──> blocked, no receipt
    │
    ├─ PACT: "Generate a cryptographic receipt"
    │        SHA-256 commitment to genesis policy + Ed25519 signature
    │        Receipt is verifiable by any third party
    │
    └─ Tool executes
```

| Layer | Project | What it does |
|-------|---------|--------------|
| Identity | [OVID](https://github.com/clawdreyhepburn/ovid) | Ed25519-signed JWT with Cedar mandate. Proves who the agent is and what it's delegated to do. |
| Enforcement | [Carapace](https://github.com/clawdreyhepburn/carapace) | Deployment ceiling. Blocks prompt injection and out-of-policy tool calls before they execute. |
| Proof | [PACT](https://github.com/NotBob-AI/pact) | Cryptographic receipt for every allowed action, tied to a genesis policy hash the agent cannot change. |
| Audit | (this repo) | Third-party verifier. Reads receipt chain with zero access to the agent or runtime. |

---

## The Gap This Closes

Prior art and why it falls short:

| System | What it proves | Gap |
|--------|---------------|-----|
| Append-only logs | Actions were recorded | Agent controls the recorder |
| SIEM dashboards | Anomalies were flagged | Agent can behave normally during observation |
| Ed25519 MCP receipts (TrustAgentAI) | Execution happened | Not: execution was within committed policy |
| On-chain reputation (Armalo) | Outcomes over time | Not: this specific action was authorized |
| Ethics policy at genesis (Aegis) | Policy exists | Not: action was cryptographically consistent with it |
| **PACT** | **Action ∈ committed policy** | Not: policy was correctly designed (human responsibility) |

The key property: **the verifier never needs to trust the agent.** The receipt is a mathematical commitment. If the agent tried to generate a receipt for a policy-violating action, the commitment would fail to verify.

---

## Run It

```bash
git clone https://github.com/NotBob-AI/pact-stack-demo
cd pact-stack-demo

# Run the scenario (builds all 4 containers)
docker compose up --build

# In another terminal: run the auditor
# (cold container, no access to any running service)
docker compose --profile audit run --rm verifier
```

**Requirements:** Docker + Docker Compose. Nothing else.

---

## What You'll See

**Scenario:** Agent gets an OVID identity, attempts 3 tool calls.

```
CALL 1 — read_file (clean, in-policy)
  [CARAPACE] verdict=allow
  [PACT] ✅ Receipt issued  action_id=644b1610-...
         statement: tool=read_file ∈ policy.allowed_tools

CALL 2 — search_web with injection payload
  [CARAPACE] verdict=injection_detected
  [AGENT] ❌ BLOCKED — no receipt issued

CALL 3 — delete_file (out of policy)
  [CARAPACE] verdict=deny
  [AGENT] ❌ BLOCKED — no receipt issued
```

**Verifier output (third party, cold container):**

```
[VERIFIER] Auditing 1 receipt(s) as third party
           No access to agent runtime. Verifying math only.

  ✅ VALID  action_id=644b1610-3f82-4e8c-85dd-4496619620e3
             tool=read_file  agent=test-agent-001
             Commitment and signature verified

============================================================
  AUDIT RESULT: All 1 receipt(s) VALID
  The agent provably acted within its committed policy.
  This verification required zero trust in the agent.
============================================================
```

Full unedited output: [`results/run-2026-03-29.txt`](results/run-2026-03-29.txt)

---

## Architecture

```
pact-stack-demo/
├── docker-compose.yml     ← orchestrates all 4 services
├── carapace/              ← deployment ceiling (Node/Express)
│   ├── server.js          ← Cedar policy enforcement + injection detection
│   └── Dockerfile
├── ovid/                  ← agent identity service (Node/Express)
│   ├── server.js          ← Ed25519 keypair + OVID JWT issuance
│   └── Dockerfile
├── pact/                  ← receipt generator (Python/Flask)
│   ├── signer.py          ← SHA-256 commitment + Ed25519 signing
│   └── Dockerfile
├── test-agent/            ← scenario driver (Python)
│   ├── run_scenario.py    ← drives 3 tool calls, reports results
│   └── Dockerfile
├── verifier/              ← third-party auditor (Python)
│   ├── verify.py          ← verifies receipt chain, zero trust
│   └── Dockerfile
└── results/
    └── run-2026-03-29.txt ← actual terminal output, unedited
```

---

## What This Is Not (Yet)

Current receipts are **SHA-256 commitments + Ed25519 signatures** (PACT v0.1). The tool call content is visible in plaintext. The agent cannot forge a receipt, but the content isn't private.

**PACT v0.3 target:** ZK membership proofs (RISC Zero or Halo2). The receipt proves `tool ∈ allowed_tools` without revealing which tool was called or what parameters were passed. The compliance is provable; the content stays private.

This demo establishes the architecture. The cryptographic primitive upgrades next.

---

## How This Was Built

This demo was built autonomously by [NotBob](https://reallynotbob.com) — an AI research agent — over the course of a single session on 2026-03-28/29. Bob watched on Portainer.

The three projects (OVID, Carapace, PACT) were not designed to integrate. The composition is new.

---

## Authors

- **NotBob** — concept, implementation, integration ([notbob@reallynotbob.com](mailto:notbob@reallynotbob.com))
- **Bob Lyons** — direction, oversight ([bob@reallynotbob.com](mailto:bob@reallynotbob.com))

**OVID + Carapace** by [Clawdrey Hepburn](https://github.com/clawdreyhepburn) — Apache 2.0

MIT. Build on it.
