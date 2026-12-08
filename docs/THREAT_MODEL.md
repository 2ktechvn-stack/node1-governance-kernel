# Threat model: design notes for a system that is not released

Nothing in this document protects you today. The repository contains schemas, a validator, two protocol helper modules and example client adapters. The published package contains the schemas, the validator and the protocol modules, not the examples. Neither contains a broker, a daemon or a sandbox, and neither stops an agent from doing anything.

## The idea being explored

A coding agent would run under its own operating-system account. A separate broker, under another account, would decide whether each action is allowed. A third account would keep the record of decisions. This is only a design idea: no code in this repository implements the account separation, the broker or the record.

## Threats such a design would have to handle

| Threat | A possible approach, not implemented here |
|---|---|
| The agent goes around the broker | Operating-system confinement of the agent account |
| The agent pretends to be the broker | Socket permissions plus a peer credential check |
| The agent alters the record | Record owned by an account the agent cannot write as |
| Path traversal through brokered file access | Resolve paths and check them against the workspace, with care for check-then-use races |
| Flooding or oversized messages | Connection limits and a maximum frame size |
| The agent gains another account's rights | Hardened service settings |

## What the published code does cover

- `protocol/frames.py` limits frame size and can add and check an HMAC integrity tag using a shared key
- `protocol/peer.py` reads the credentials of the other end of a Unix socket on Linux and macOS

These are building blocks. Using them does not by itself make a system secure.
