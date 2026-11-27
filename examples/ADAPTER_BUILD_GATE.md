# GATE BUILD HAI ADAPTER EXAMPLE

RUN_ID: M3-OSS-ADAPTERS-20261116-01
EXECUTION APPROVAL: CHAIRMAN APPROVED — chỉ thị trực tiếp của người dùng ngày 2026-11-16.
CORE REFERENCE: CORE-D169; NEXT_D giữ CORE-D170.
REPORT PATH: `examples/ADAPTER_BUILD_REPORT.md`.

## Scope

Build trong `examples/codex-cli/` và `examples/claude-code/`: broker admission qua AF_UNIX, argument SHA-256, fail-closed, Evidence Manifest, mock offline, MCP proxy, README và integration tests.

## Evidence plan

Chạy unit/integration tests trên Windows; chạy ca AF_UNIX trên WSL; chạy standalone mock; validate manifest bằng JSON Schema; verify SHA-256 cho mọi artifact; chạy lesson drift và enforcer.

## Prohibited

Không dùng bí mật hoặc dữ liệu khách hàng. Không kết nối hệ đang phục vụ thật. Không mở phát hành công khai. Không sửa CORE, protocol, schema hoặc validator.
