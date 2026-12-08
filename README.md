<p align="center">
  <img src="https://raw.githubusercontent.com/2ktechvn-stack/node1-governance-kernel/master/docs/node1-logo.png" alt="Node1 Governance Kernel" width="400">
</p>

# Node1 Governance Kernel

**Schemas and a validator for writing down what an AI coding agent may do. Early stage: nothing in this repository blocks an agent at runtime.**

[![License](https://img.shields.io/badge/license-Apache%202.0-blue.svg)](https://github.com/2ktechvn-stack/node1-governance-kernel/blob/master/LICENSE)

## What is in this repository

- Five JSON schemas: task packet, risk boundary, plan baseline, evidence manifest, independence receipt
- A command-line validator that checks a document against one of those schemas
- Two small protocol modules: length-bounded JSON frames with optional HMAC, and Unix peer credential lookup (Linux, macOS)
- Example client adapters for Claude Code (MCP) and Codex CLI. They ask a broker for permission, and **no broker is included**: you can only run them against their offline mock, or against a compatible broker that you supply separately
- Tests

## What is not here

- No broker, no daemon, no sandbox, no AppArmor profiles
- No enforcement: nothing in this package stops an agent from doing anything
- No audit log protection
- No compliance certification

[docs/THREAT_MODEL.md](https://github.com/2ktechvn-stack/node1-governance-kernel/blob/master/docs/THREAT_MODEL.md) describes an intended design that is not released.

## Quick Start

This checks the **structure** of a governance document (schema validation). It does not block, sandbox or monitor an agent.

```bash
pip install "node1-governance-kernel[validator]==0.1.2"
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

## Design direction (not released)

We think limits on agents should be enforced outside the agent's own context, for example by operating-system user separation with a broker that admits or refuses each action. This repository does not do that. Do not rely on it for protection.

## Feedback

We would like to hear where the schemas do not fit your workflow, and which edge cases the validator gets wrong. See [CONTRIBUTING.md](https://github.com/2ktechvn-stack/node1-governance-kernel/blob/master/CONTRIBUTING.md).

## Security reports

Please do not open a public issue. Use ["Report a vulnerability"](https://github.com/2ktechvn-stack/node1-governance-kernel/security/advisories/new) on the repository's Security tab.

## License

Apache License 2.0, see [LICENSE](https://github.com/2ktechvn-stack/node1-governance-kernel/blob/master/LICENSE).
