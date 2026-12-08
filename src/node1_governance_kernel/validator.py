#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate JSON documents against node1-governance-kernel schemas.

Usage:
    python -m node1_governance_kernel.validator schemas/task_packet.schema.json my_packet.json
    python -m node1_governance_kernel.validator --all-schemas data/
"""

import argparse
import json
import sys
from pathlib import Path

from node1_governance_kernel import strict_json

try:
    import jsonschema  # noqa: F401
    from jsonschema import Draft202012Validator
except ImportError:
    print(
        "ERROR: jsonschema is required. Install with: "
        'pip install "node1-governance-kernel[validator]"',
        file=sys.stderr,
    )
    sys.exit(2)


def load_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        return strict_json.load(f)


def _version() -> str:
    from node1_governance_kernel import __version__

    return __version__


def packaged_schema_path(name: str) -> Path | None:
    """Return the path of a schema shipped inside this package, or None.

    ``name`` may be ``task_packet`` or ``task_packet.schema.json``.
    """
    from importlib import resources

    stem = name[: -len(".schema.json")] if name.endswith(".schema.json") else name
    if not stem.replace("_", "").isalnum():
        return None
    candidate = resources.files("node1_governance_kernel").joinpath(
        "schemas", f"{stem}.schema.json"
    )
    return Path(str(candidate)) if candidate.is_file() else None


def resolve_schema(arg: str) -> str:
    """A bare name (e.g. ``task_packet``) selects a packaged schema first, so a
    stray local file of the same name cannot silently replace it. Anything that
    contains a path separator is read as a file."""
    has_separator = ("/" in arg) or ("\\" in arg)
    if not has_separator:
        packaged = packaged_schema_path(arg)
        if packaged is not None:
            return str(packaged)
    if Path(arg).is_file():
        return arg
    names = sorted(
        p.name[: -len(".schema.json")]
        for p in Path(str(packaged_schema_dir())).glob("*.schema.json")
    )
    print(
        f"ERROR: schema not found: {arg}. Use a file path or one of: {', '.join(names)}",
        file=sys.stderr,
    )
    sys.exit(2)


def packaged_schema_dir() -> Path:
    from importlib import resources

    return Path(str(resources.files("node1_governance_kernel").joinpath("schemas")))


def validate_document(schema_path: str, document_path: str) -> list:
    """Validate a JSON document against a schema. Returns list of error messages."""
    schema = load_json(schema_path)
    document = load_json(document_path)

    validator = Draft202012Validator(
        schema, format_checker=Draft202012Validator.FORMAT_CHECKER
    )
    errors = []
    for error in sorted(
        validator.iter_errors(document), key=lambda e: list(e.absolute_path)
    ):
        path = ".".join(str(p) for p in error.absolute_path) or "(root)"
        errors.append(f"  {path}: {error.message}")
    return errors


def match_schema_name(doc_stem: str, schema_names: list) -> str | None:
    """Pick the schema for a document: its file name must be the schema name,
    optionally followed by ``_`` or ``-`` and a suffix (``task_packet_1.json``).
    The longest matching name wins, so overlapping names are deterministic."""
    hits = [
        n
        for n in schema_names
        if doc_stem == n or doc_stem.startswith(n + "_") or doc_stem.startswith(n + "-")
    ]
    return max(hits, key=len) if hits else None


def validate_all_schemas(schema_dir: str, document_dir: str) -> dict:
    """Validate all documents in a directory against matching schemas.

    Raises OSError subclasses (NotADirectoryError, FileNotFoundError) for bad
    inputs; the CLI maps those to exit code 2.
    """
    schema_dir = Path(schema_dir)
    document_dir = Path(document_dir)
    if not schema_dir.is_dir():
        raise NotADirectoryError(f"not a directory: {schema_dir}")
    if not document_dir.is_dir():
        raise NotADirectoryError(f"not a directory: {document_dir}")
    schema_files = {
        p.name[: -len(".schema.json")]: p
        for p in sorted(schema_dir.glob("*.schema.json"))
    }
    if not schema_files:
        raise FileNotFoundError(f"no schema files found in {schema_dir}")

    for schema_path in schema_files.values():
        # Fail on any broken schema, whether or not a document uses it.
        Draft202012Validator.check_schema(load_json(str(schema_path)))

    results = {}
    for doc_path in sorted(document_dir.glob("*.json")):
        name = match_schema_name(doc_path.stem, list(schema_files))
        if name is None:
            results[f"{doc_path.name} vs (no matching schema)"] = [
                "  (root): file name does not start with a schema name"
            ]
            continue
        schema_path = schema_files[name]
        errors = validate_document(str(schema_path), str(doc_path))
        results[f"{doc_path.name} vs {schema_path.name}"] = errors
    return results


def main():
    parser = argparse.ArgumentParser(
        description="Validate against node1-governance-kernel schemas"
    )
    parser.add_argument(
        "--all-schemas",
        nargs="+",
        metavar="DIR",
        help="With one DIR: check all schemas compile. With two DIRs: validate docs in DIR2 against schemas in DIR1.",
    )
    parser.add_argument(
        "--version", action="version", version=f"node1-validate {_version()}"
    )
    parser.add_argument(
        "schema",
        nargs="?",
        help="Schema file path, or a packaged schema name (e.g. task_packet)",
    )
    parser.add_argument("document", nargs="?", help="Path to JSON document to validate")
    args = parser.parse_args()

    if args.all_schemas:
        if len(args.all_schemas) == 1:
            schema_dir = Path(args.all_schemas[0])
            if not schema_dir.is_dir():
                print(f"ERROR: not a directory: {schema_dir}", file=sys.stderr)
                sys.exit(2)
            schema_files = sorted(schema_dir.glob("*.schema.json"))
            if not schema_files:
                print(f"ERROR: no schema files found in {schema_dir}", file=sys.stderr)
                sys.exit(2)
            loaded = []
            for schema_path in schema_files:
                try:
                    loaded.append((schema_path, load_json(str(schema_path))))
                except json.JSONDecodeError as e:
                    print(
                        f"ERROR: {schema_path.name} is not valid JSON: {e}",
                        file=sys.stderr,
                    )
                    sys.exit(2)
                except (OSError, UnicodeDecodeError) as e:
                    print(
                        f"ERROR: cannot read {schema_path.name}: {e}", file=sys.stderr
                    )
                    sys.exit(2)
            any_fail = False
            for schema_path, schema in loaded:
                try:
                    Draft202012Validator.check_schema(schema)
                    print(f"PASS: {schema_path.name}")
                except jsonschema.exceptions.SchemaError as e:
                    any_fail = True
                    print(f"FAIL: {schema_path.name} - {e.message}")
            sys.exit(1 if any_fail else 0)
        else:
            if len(args.all_schemas) != 2:
                parser.error("--all-schemas takes one or two directories")
            try:
                results = validate_all_schemas(args.all_schemas[0], args.all_schemas[1])
            except json.JSONDecodeError as e:
                print(f"ERROR: not valid JSON: {e}", file=sys.stderr)
                sys.exit(2)
            except (OSError, UnicodeDecodeError) as e:
                print(f"ERROR: cannot read input: {e}", file=sys.stderr)
                sys.exit(2)
            except jsonschema.exceptions.SchemaError as e:
                print(f"FAIL: a schema does not compile: {e.message}")
                sys.exit(1)
            except jsonschema.exceptions.RefResolutionError as e:
                print(f"ERROR: unresolved $ref in schema: {e}", file=sys.stderr)
                sys.exit(2)
            if not results:
                print("ERROR: no documents found to validate", file=sys.stderr)
                sys.exit(2)
            any_fail = False
            for pair, errors in results.items():
                if errors:
                    any_fail = True
                    print(f"FAIL: {pair} — {len(errors)} error(s):")
                    for err in errors:
                        print(err)
                else:
                    print(f"PASS: {pair}")
            sys.exit(1 if any_fail else 0)

    if not args.schema or not args.document:
        parser.error("schema and document are required (or use --all-schemas)")

    schema_path = resolve_schema(args.schema)
    try:
        Draft202012Validator.check_schema(load_json(schema_path))
        errors = validate_document(schema_path, args.document)
    except FileNotFoundError as e:
        print(f"ERROR: file not found: {e.filename}", file=sys.stderr)
        sys.exit(2)
    except json.JSONDecodeError as e:
        print(f"ERROR: not valid JSON: {e}", file=sys.stderr)
        sys.exit(2)
    except (OSError, UnicodeDecodeError) as e:
        print(f"ERROR: cannot read input: {e}", file=sys.stderr)
        sys.exit(2)
    except jsonschema.exceptions.SchemaError as e:
        print(f"ERROR: schema is not a valid JSON Schema: {e.message}", file=sys.stderr)
        sys.exit(2)
    except jsonschema.exceptions.RefResolutionError as e:
        print(f"ERROR: unresolved $ref in schema: {e}", file=sys.stderr)
        sys.exit(2)
    if errors:
        print(f"FAIL: {len(errors)} validation error(s):")
        for err in errors:
            print(err)
        sys.exit(1)
    else:
        print("PASS: document is valid")
        sys.exit(0)


if __name__ == "__main__":
    main()
