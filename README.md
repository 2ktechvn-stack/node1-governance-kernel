<p align="center">
  <img src="docs/node1-logo.png" alt="Node1 AI — Governance Kernel" width="400">
</p>

# Node1 Governance Kernel

**Your AI agent can delete its own audit log. This fixes that.**

[![PyPI](https://img.shields.io/pypi/v/node1-governance-kernel)](https://pypi.org/project/node1-governance-kernel/)
[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](LICENSE)
[![Tests](https://img.shields.io/badge/conformance-25%2F25%20PASS-brightgreen)]()

## The Problem

AI coding agents (Claude Code, Codex CLI, Cursor) enforce safety rules inside the model's own context. A long conversation, a prompt injection, or a misrouted tool call can bypass every rule — because **the rules and the agent share the same address space**.

When you run multiple AI sessions on real operations, "the AI promised to follow the rules" is not a security model.

## The Fix: Move Enforcement to the OS

Three Unix users. The agent never talks to governance directly.

```
  ┌──────────┐       ┌──────────┐       ┌──────────────┐
  │  Agent   │──────▶│  Broker  │──────▶│  Governance   │
  │ (your AI)│ Unix  │(mediates)│ Unix  │(admits/blocks)│
  └──────────┘socket └──────────┘socket └──────────────┘
                        │
                  SO_PEERCRED
                (Broker verifies
                 caller identity)
```

The broker checks `SO_PEERCRED` on every connection — **the OS kernel verifies who is calling, not the application**. In the intended deployment, the agent account cannot modify governance files, touch the audit log, or change its own allowlist — enforced by Unix DAC, not application logic.

## What's in This Repo

This is the **spec + protocol foundation** layer — the schemas and IPC your enforcement stack is built on:

- **5 JSON schemas**: task packets, risk boundaries, plan baselines, evidence manifests, independence receipts
- **IPC protocol** with length-bounded frames
- **CLI validator** for offline conformance checking
- **Schema conformance tests**: 25/25 PASS
- **Codex CLI adapter** reference implementation

> **What it's NOT**: not a container, not a sandbox, not model-dependent. The enforcing daemons and sandbox are shipped (M2) but not yet open-sourced. This repo is the protocol standard — think: the schema layer your governance enforcement is built on.

## Quick Start

This checks the **structure** of a governance document (schema validation). It does not block an agent at runtime; runtime enforcement is the separate M2 layer.

```bash
pip install "node1-governance-kernel[validator]==0.1.1"
node1-validate --version
```

The five schemas ship inside the package, so you can refer to them by name: `task_packet`, `risk_boundary`, `plan_baseline`, `evidence_manifest`, `independence_receipt`.

Save a valid packet as `valid_task.json`:

```json
{
  "packet_id": "DEMO-001",
  "version": "1.0",
  "title": "Add a unit test for the login helper",
  "scope": {
    "files": ["tests/test_login.py"],
    "description": "Write one unit test for the login helper; touch no other file."
  },
  "risk_class": "GREEN",
  "acceptance_criteria": ["The new test passes", "No other file changed"],
  "created_at": "2026-12-02T09:00:00Z"
}
```

```bash
node1-validate task_packet valid_task.json
# PASS: document is valid          (exit code 0)
```

Now break it: set `"risk_class": "PURPLE"` and delete the `acceptance_criteria` line, save as `invalid_task.json`:

```bash
node1-validate task_packet invalid_task.json
# FAIL: 2 validation error(s):      (exit code 1)
#   (root): 'acceptance_criteria' is a required property
#   risk_class: 'PURPLE' is not one of ['GREEN', 'YELLOW', 'ORANGE', 'RED']
```

Exit codes: `0` valid, `1` invalid, `2` usage error (missing file, bad JSON, unknown schema name).

## Internal Dogfooding

We run the full stack (schemas from this repo + the M2 sandbox/daemons, not yet open-sourced) across our own AI operations:

| Metric | Value | Source |
|--------|-------|--------|
| Schema conformance | 25/25 PASS | This repo (M1) |
| Red-team attacks blocked | 19/19 | Internal M2 sandbox |
| Governance overhead P95 | 0.527s | Internal M2 sandbox |
| False positive rate | 0.0% | Internal M2 sandbox |
| AppArmor profiles | 4 (agent, broker, governance, audit) | Internal M2 sandbox |
| IPC authentication | Ed25519 signed-nonce challenge | Internal M2 sandbox |

> **Note:** Only schema conformance is verifiable from this repo alone. The other metrics come from our internal M2 deployment (privilege-separated daemons + AppArmor MAC), which will be open-sourced in M3.

In the full deployment, an unprivileged agent process is prevented from modifying the audit log or its own allowlist — enforced by Unix user separation and AppArmor MAC (M2 daemons, not by the schemas alone).

## Project Roadmap

| Milestone | Status | What |
|-----------|--------|------|
| **M1** Schemas + Protocol | ✅ Shipped | This repo — 5 schemas, IPC, CLI validator |
| **M2** Sandbox + Daemons | ✅ Shipped | AppArmor 4 profiles, HMAC mutual auth, red-team 19/19 blocked |
| **M3** OSS Runtime | 🚀 In Progress | Open-source the full privilege-separated runtime |
| **M4** Control Plane | 📋 Planned | Dashboard, SSO, compliance mapping |

## We'd Love

- **Feedback** on admission policies and schema design
- **Adapter contributions** — LangChain, CrewAI, Ollama setups
- **Bug reports** and schema edge cases

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

## Security Model

What the full governance stack relies on (this repo provides the protocol layer; enforcement is in M2/M3):
- Unix user separation (OS kernel enforcement)
- `SO_PEERCRED` for caller authentication (protocol in this repo)
- Ed25519 signed-nonce challenge authentication (M2 daemons, not yet open-sourced)
- Append-only audit logs owned by daemon user (M2 daemons)

What it does NOT rely on:
- AI agents following rules voluntarily
- Prompt engineering or system prompts
- Trust in any single AI vendor

## License

Apache License 2.0 — see [LICENSE](LICENSE).

## About

Built by [Node1 AI](https://node1.ai) 🇻🇳 — governance infrastructure for AI agent operations.

GitHub: [2ktechvn-stack/node1-governance-kernel](https://github.com/2ktechvn-stack/node1-governance-kernel)
