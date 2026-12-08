# SPDX-License-Identifier: Apache-2.0
"""CLI contract: 0 valid, 1 invalid document, 2 usage/input error."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[2]
PKT = HERE / "tests" / "fixtures"


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, "-m", "node1_governance_kernel.validator", *args],
        capture_output=True,
        text=True,
        cwd=cwd,
    )


def test_valid_packet_exit_0():
    r = run("task_packet", str(PKT / "valid_task.json"))
    assert r.returncode == 0 and "PASS" in r.stdout


def test_invalid_packet_exit_1_with_exactly_two_errors():
    r = run("task_packet", str(PKT / "invalid_task.json"))
    assert r.returncode == 1
    assert "2 validation error(s)" in r.stdout
    assert "acceptance_criteria" in r.stdout and "PURPLE" in r.stdout


def test_missing_document_exit_2():
    assert run("task_packet", "nope.json").returncode == 2


def test_broken_json_exit_2(tmp_path):
    f = tmp_path / "bad.json"
    f.write_text("{not json", encoding="utf-8")
    assert run("task_packet", str(f)).returncode == 2


def test_bad_utf8_exit_2(tmp_path):
    f = tmp_path / "bad.json"
    f.write_bytes(b"\xff\xfe\x00{")
    assert run("task_packet", str(f)).returncode == 2


def test_directory_as_document_exit_2(tmp_path):
    assert run("task_packet", str(tmp_path)).returncode == 2


def test_unknown_schema_name_exit_2():
    assert run("no_such_schema", str(PKT / "valid_task.json")).returncode == 2


def test_invalid_schema_file_exit_2(tmp_path):
    s = tmp_path / "s.schema.json"
    s.write_text(json.dumps({"type": 12}), encoding="utf-8")
    assert run(str(s), str(PKT / "valid_task.json")).returncode == 2


def test_local_file_cannot_shadow_packaged_name(tmp_path):
    (tmp_path / "task_packet").write_text('{"type": "string"}', encoding="utf-8")
    r = run("task_packet", str(PKT / "valid_task.json"), cwd=tmp_path)
    assert r.returncode == 0


@pytest.mark.parametrize(
    "name",
    [
        "task_packet",
        "risk_boundary",
        "plan_baseline",
        "evidence_manifest",
        "independence_receipt",
    ],
)
def test_all_five_packaged_schemas_are_valid_json_schemas(name, tmp_path):
    from jsonschema import Draft202012Validator

    from node1_governance_kernel.validator import load_json, packaged_schema_path

    p = packaged_schema_path(name)
    assert p is not None
    Draft202012Validator.check_schema(load_json(str(p)))


def test_all_schemas_empty_doc_dir_exit_2(tmp_path):
    (tmp_path / "s").mkdir()
    (tmp_path / "d").mkdir()
    r = run("--all-schemas", str(tmp_path / "s"), str(tmp_path / "d"))
    assert r.returncode == 2


def test_all_schemas_one_dir_missing_exit_2(tmp_path):
    assert run("--all-schemas", str(tmp_path / "nope")).returncode == 2


def test_all_schemas_one_dir_empty_exit_2(tmp_path):
    assert run("--all-schemas", str(tmp_path)).returncode == 2


def test_all_schemas_one_dir_broken_schema_is_fail_exit_1(tmp_path):
    (tmp_path / "x.schema.json").write_text(json.dumps({"type": 12}), encoding="utf-8")
    assert run("--all-schemas", str(tmp_path)).returncode == 1


def test_all_schemas_two_dirs_bad_json_exit_2(tmp_path):
    s, d = tmp_path / "s", tmp_path / "d"
    s.mkdir()
    d.mkdir()
    (s / "task_packet.schema.json").write_text("{bad", encoding="utf-8")
    (d / "task_packet_1.json").write_text("{}", encoding="utf-8")
    assert run("--all-schemas", str(s), str(d)).returncode == 2


def test_all_schemas_two_dirs_bad_utf8_doc_exit_2(tmp_path):
    s, d = tmp_path / "s", tmp_path / "d"
    s.mkdir()
    d.mkdir()
    (s / "task_packet.schema.json").write_text("{}", encoding="utf-8")
    (d / "task_packet_1.json").write_bytes(bytes([0xFF, 0xFE, 0x00, 0x7B]))
    assert run("--all-schemas", str(s), str(d)).returncode == 2


def test_all_schemas_two_dirs_unmatched_doc_is_fail_exit_1(tmp_path):
    s, d = tmp_path / "s", tmp_path / "d"
    s.mkdir()
    d.mkdir()
    (s / "task_packet.schema.json").write_text("{}", encoding="utf-8")
    (d / "other.json").write_text("{}", encoding="utf-8")
    assert run("--all-schemas", str(s), str(d)).returncode == 1


def test_all_schemas_three_dirs_rejected_exit_2(tmp_path):
    assert (
        run("--all-schemas", str(tmp_path), str(tmp_path), str(tmp_path)).returncode
        == 2
    )


def _dirs(tmp_path):
    s, d = tmp_path / "s", tmp_path / "d"
    s.mkdir()
    d.mkdir()
    return s, d


def test_all_schemas_one_dir_bad_json_schema_exit_2(tmp_path):
    (tmp_path / "x.schema.json").write_text("{bad", encoding="utf-8")
    assert run("--all-schemas", str(tmp_path)).returncode == 2


def test_all_schemas_one_dir_bad_utf8_schema_exit_2(tmp_path):
    (tmp_path / "x.schema.json").write_bytes(bytes([0xFF, 0xFE, 0x00, 0x7B]))
    assert run("--all-schemas", str(tmp_path)).returncode == 2


def test_all_schemas_two_dirs_missing_schema_dir_with_docs_exit_2(tmp_path):
    _, d = _dirs(tmp_path)
    (d / "task_packet_1.json").write_text("{}", encoding="utf-8")
    assert run("--all-schemas", str(tmp_path / "nope"), str(d)).returncode == 2


def test_all_schemas_two_dirs_empty_schema_dir_with_docs_exit_2(tmp_path):
    s, d = _dirs(tmp_path)
    (d / "task_packet_1.json").write_text("{}", encoding="utf-8")
    assert run("--all-schemas", str(s), str(d)).returncode == 2


def test_all_schemas_overlapping_names_longest_match_wins(tmp_path):
    s, d = _dirs(tmp_path)
    (s / "task.schema.json").write_text(
        json.dumps({"type": "string"}), encoding="utf-8"
    )
    (s / "task_packet.schema.json").write_text("{}", encoding="utf-8")
    (d / "task_packet_1.json").write_text("{}", encoding="utf-8")
    r = run("--all-schemas", str(s), str(d))
    assert r.returncode == 0 and "vs task_packet.schema.json" in r.stdout


def test_all_schemas_substring_only_name_is_unmatched_exit_1(tmp_path):
    s, d = _dirs(tmp_path)
    (s / "task_packet.schema.json").write_text("{}", encoding="utf-8")
    (d / "my_task_packet.json").write_text("{}", encoding="utf-8")
    assert run("--all-schemas", str(s), str(d)).returncode == 1


def test_orange_risk_class_is_accepted(tmp_path):
    doc = json.loads((PKT / "valid_task.json").read_text(encoding="utf-8"))
    doc["risk_class"] = "ORANGE"
    f = tmp_path / "orange.json"
    f.write_text(json.dumps(doc), encoding="utf-8")
    assert run("task_packet", str(f)).returncode == 0


def test_unknown_risk_class_still_rejected(tmp_path):
    doc = json.loads((PKT / "valid_task.json").read_text(encoding="utf-8"))
    doc["risk_class"] = "PURPLE"
    f = tmp_path / "purple.json"
    f.write_text(json.dumps(doc), encoding="utf-8")
    assert run("task_packet", str(f)).returncode == 1


def test_all_schemas_two_dirs_unused_broken_schema_is_fail_exit_1(tmp_path):
    s, d = _dirs(tmp_path)
    (s / "task_packet.schema.json").write_text("{}", encoding="utf-8")
    (s / "unused.schema.json").write_text(json.dumps({"type": 12}), encoding="utf-8")
    (d / "task_packet_1.json").write_text("{}", encoding="utf-8")
    assert run("--all-schemas", str(s), str(d)).returncode == 1


def test_duplicate_key_in_document_exit_2(tmp_path):
    f = tmp_path / "dup.json"
    f.write_text('{"risk_class": "GREEN", "risk_class": "RED"}', encoding="utf-8")
    assert run("task_packet", str(f)).returncode == 2


def test_nan_in_document_exit_2(tmp_path):
    f = tmp_path / "nan.json"
    f.write_text('{"x": NaN}', encoding="utf-8")
    assert run("task_packet", str(f)).returncode == 2


def test_duplicate_key_in_schema_exit_2(tmp_path):
    s = tmp_path / "s.schema.json"
    s.write_text('{"type": "object", "type": "string"}', encoding="utf-8")
    assert run(str(s), str(PKT / "valid_task.json")).returncode == 2


def test_all_schemas_two_dirs_duplicate_key_doc_exit_2(tmp_path):
    s, d = _dirs(tmp_path)
    (s / "task_packet.schema.json").write_text("{}", encoding="utf-8")
    (d / "task_packet_1.json").write_text('{"a": 1, "a": 2}', encoding="utf-8")
    assert run("--all-schemas", str(s), str(d)).returncode == 2


def test_all_schemas_one_dir_duplicate_key_schema_exit_2(tmp_path):
    (tmp_path / "x.schema.json").write_text(
        '{"type": "object", "type": "string"}', encoding="utf-8"
    )
    assert run("--all-schemas", str(tmp_path)).returncode == 2


def test_deeply_nested_document_exit_2(tmp_path):
    f = tmp_path / "deep.json"
    f.write_text("[" * 30000 + "]" * 30000, encoding="utf-8")
    assert run("task_packet", str(f)).returncode == 2


def test_bad_date_time_is_rejected(tmp_path):
    doc = json.loads((PKT / "valid_task.json").read_text(encoding="utf-8"))
    doc["created_at"] = "not-a-date"
    f = tmp_path / "baddate.json"
    f.write_text(json.dumps(doc), encoding="utf-8")
    r = run("task_packet", str(f))
    assert r.returncode == 1 and "created_at" in r.stdout
