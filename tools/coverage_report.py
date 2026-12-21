"""Publish only the two native package measurements, bound to their Git source.

This is an export operation: coverage.py parses source but does not import or
execute it. The native ``make check`` command remains the coverage threshold gate.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import sqlite3
import subprocess
import tempfile
import tomllib
import xml.etree.ElementTree as ET
from contextlib import contextmanager
from pathlib import Path

import coverage

SCOPES = (
    ("contracts/tools", "pic_contracts"),
    ("converters/fixtures", "pic_fixture_converters"),
)
MAX_DATABASE_BYTES = 50 * 1024 * 1024


def _git(root: Path, *arguments: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(root), *arguments])


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _regular(root: Path, path: Path) -> bytes:
    if (
        not path.is_relative_to(root)
        or any(item.is_symlink() for item in (path, *path.parents) if item.is_relative_to(root))
        or not path.is_file()
    ):
        raise ValueError(f"source or database must be a regular contained file: {path.name}")
    return path.read_bytes()


def _inventory(root: Path, commit: str, scope: str, config: str) -> tuple[dict, bytes]:
    entries = _git(root, "ls-tree", "-rz", commit, "--", scope, config)
    files = {}
    config_bytes = None
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        header, raw_name = entry.split(b"\t", 1)
        mode, kind, blob = header.decode("ascii").split()
        name = raw_name.decode("utf-8")
        if name != config and not name.endswith(".py"):
            continue
        if mode not in {"100644", "100755"} or kind != "blob":
            raise ValueError(f"tracked source must be a regular Git blob: {name}")
        data = _regular(root, root / name)
        if data != _git(root, "cat-file", "blob", blob):
            raise ValueError(f"source/config differs from the tested commit: {name}")
        if name == config:
            config_bytes = data
        else:
            files[name] = {
                "git_blob": blob,
                "sha256": _sha256(data),
                "physical_lines": len(data.decode("utf-8").splitlines()),
            }
    if config_bytes is None or not files:
        raise ValueError(f"missing tracked source/config for {scope}")
    observed = set()
    for path in (root / scope).rglob("*"):
        if path.is_symlink():
            raise ValueError(f"symlink in measured source: {path.name}")
        if path.suffix == ".py":
            observed.add(path.relative_to(root).as_posix())
    if observed != set(files):
        raise ValueError(f"untracked or missing Python source in {scope}")
    return files, config_bytes


@contextmanager
def _analysis_directory(path: Path):
    previous = Path.cwd()
    os.chdir(path)
    try:
        yield
    finally:
        os.chdir(previous)
        # load() resets coverage.py's relative-path base without starting a
        # collector or reading a parent measurement database.
        coverage.Coverage(data_file=None, config_file=False).load()


def _line_set(value, limit: int, label: str) -> set[int]:
    if (
        not isinstance(value, list)
        or any(type(line) is not int or not 1 <= line <= limit for line in value)
        or len(value) != len(set(value))
    ):
        raise ValueError(f"invalid {label} lines")
    return set(value)


def _branch_set(value, statements: set[int], limit: int) -> set[tuple[int, int]]:
    if not isinstance(value, list):
        raise ValueError("invalid branch measurement")
    result = set()
    for pair in value:
        if not isinstance(pair, list) or len(pair) != 2 or any(type(x) is not int for x in pair):
            raise ValueError("invalid branch pair")
        source, target = pair
        if source not in statements or target == 0 or not -limit <= target <= limit:
            raise ValueError("branch outside executable source")
        result.add((source, target))
    if len(result) != len(value):
        raise ValueError("duplicate branch measurement")
    return result


def _package(root: Path, commit: str, directory: str, package: str) -> tuple[dict, dict]:
    scope = f"{directory}/src/{package}"
    config_name = f"{directory}/pyproject.toml"
    inventory, config_bytes = _inventory(root, commit, scope, config_name)
    config = tomllib.loads(config_bytes.decode("utf-8"))["tool"]["coverage"]
    if config["run"].get("source") != [package] or config["run"].get("branch") is not True:
        raise ValueError("coverage config must retain the native package and branch scope")
    floor = config.get("report", {}).get("fail_under")
    if type(floor) not in {int, float} or floor < 80:
        raise ValueError("native coverage floor must remain at least 80")
    database = root / directory / ".coverage"
    before = _regular(root, database)
    if not before or len(before) > MAX_DATABASE_BYTES:
        raise ValueError("empty or oversized coverage database")
    with sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True) as connection:
        producer_version = connection.execute(
            "SELECT value FROM meta WHERE key='version'"
        ).fetchone()
    if producer_version != (coverage.__version__,):
        raise ValueError("database and exporter coverage.py versions must match")
    measured = {}
    with (
        _analysis_directory(root / directory),
        tempfile.TemporaryDirectory(prefix="rac-coverage-") as temp,
    ):
        cov = coverage.Coverage(
            data_file=str(database),
            config_file=str(root / config_name),
            source=[str(root / scope)],
        )
        cov.load()
        data = cov.get_data()
        if not data.has_arcs():
            raise ValueError("native database has no branch measurement")
        for name in data.measured_files():
            path = Path(name)
            path = path if path.is_absolute() else Path.cwd() / path
            relative = path.resolve().relative_to(root).as_posix()
            if relative not in inventory:
                raise ValueError(f"database contains source outside the declared scope: {relative}")
            limit = inventory[relative]["physical_lines"]
            _line_set(data.lines(name) or [], limit, "database")
        report_path = Path(temp) / "coverage.json"
        cov.json_report(outfile=str(report_path))
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report["meta"]["branch_coverage"] is not True:
            raise ValueError("JSON report has no branch measurement")
        for name, measurement in report["files"].items():
            path = Path(name)
            path = path if path.is_absolute() else Path.cwd() / path
            relative = path.resolve().relative_to(root).as_posix()
            if relative not in inventory or relative in measured:
                raise ValueError(f"report source is outside scope or duplicated: {relative}")
            _, statements, excluded, missing, _ = cov.analysis2(str(path))
            limit = inventory[relative]["physical_lines"]
            statements = _line_set(statements, limit, "executable")
            executed = _line_set(measurement["executed_lines"], limit, "executed")
            absent = _line_set(measurement["missing_lines"], limit, "missing")
            if executed & absent or executed | absent != statements or absent != set(missing):
                raise ValueError("line measurement differs from authoritative source analysis")
            # coverage.py can exclude a virtual EOF for an ellipsis body. It is
            # never emitted as executable coverage and must match analysis2.
            if measurement["excluded_lines"] != excluded:
                raise ValueError("excluded lines differ from authoritative source analysis")
            covered_branches = _branch_set(measurement["executed_branches"], statements, limit)
            missing_branches = _branch_set(measurement["missing_branches"], statements, limit)
            if covered_branches & missing_branches:
                raise ValueError("overlapping branch measurement")
            branches = covered_branches | missing_branches
            summary = measurement["summary"]
            expected = {
                "num_statements": len(statements),
                "covered_lines": len(executed),
                "missing_lines": len(absent),
                "num_branches": len(branches),
                "covered_branches": len(covered_branches),
                "missing_branches": len(missing_branches),
            }
            if any(
                type(summary.get(key)) is not int or summary[key] != value
                for key, value in expected.items()
            ):
                raise ValueError("coverage summary does not match measured source")
            measured[relative] = {
                **inventory[relative],
                "lines": sorted(statements),
                "executed": sorted(executed),
                "branches": sorted(branches),
                "covered_branches": sorted(covered_branches),
            }
    if set(measured) != set(inventory) or not any(item["executed"] for item in measured.values()):
        raise ValueError(f"incomplete or empty package measurement: {scope}")
    if _regular(root, database) != before:
        raise ValueError("coverage database changed during export")
    # Reject a source/config change during analysis as well as before it.
    if _inventory(root, commit, scope, config_name)[0] != inventory:
        raise ValueError("source inventory changed during export")
    return measured, {
        "scope": scope,
        "config": config_name,
        "config_sha256": _sha256(config_bytes),
        "database_sha256": _sha256(before),
        "coverage_version": coverage.__version__,
    }


def _rate(covered: int, total: int) -> str:
    return f"{covered / total:.12g}" if total else "0"


def _xml(files: dict) -> tuple[bytes, dict, list]:
    totals = {
        "files": len(files),
        "lines": 0,
        "covered_lines": 0,
        "branches": 0,
        "covered_branches": 0,
    }
    document = ET.Element("coverage", {"version": "rac-package-coverage-1"})
    ET.SubElement(ET.SubElement(document, "sources"), "source").text = "."
    packages = ET.SubElement(document, "packages")
    manifest = []
    for directory, package in SCOPES:
        package_node = ET.SubElement(packages, "package", {"name": package})
        classes = ET.SubElement(package_node, "classes")
        for name, item in sorted(files.items()):
            if not name.startswith(f"{directory}/src/{package}/"):
                continue
            counts = {
                "lines": len(item["lines"]),
                "covered_lines": len(item["executed"]),
                "branches": len(item["branches"]),
                "covered_branches": len(item["covered_branches"]),
            }
            for key, value in counts.items():
                totals[key] += value
            manifest.append(
                {
                    "path": name,
                    **{k: item[k] for k in ("git_blob", "sha256", "physical_lines")},
                    **counts,
                }
            )
            node = ET.SubElement(
                classes,
                "class",
                {
                    "name": name,
                    "filename": name,
                    "line-rate": _rate(counts["covered_lines"], counts["lines"]),
                    "branch-rate": _rate(counts["covered_branches"], counts["branches"]),
                },
            )
            lines = ET.SubElement(node, "lines")
            for number in item["lines"]:
                attributes = {"number": str(number), "hits": str(int(number in item["executed"]))}
                possible = sum(source == number for source, _ in item["branches"])
                if possible:
                    covered = sum(source == number for source, _ in item["covered_branches"])
                    attributes.update(
                        {
                            "branch": "true",
                            "condition-coverage": (
                                f"{100 * covered / possible:.12g}% ({covered}/{possible})"
                            ),
                        }
                    )
                ET.SubElement(lines, "line", attributes)
    document.attrib.update(
        {
            "lines-valid": str(totals["lines"]),
            "lines-covered": str(totals["covered_lines"]),
            "branches-valid": str(totals["branches"]),
            "branches-covered": str(totals["covered_branches"]),
            "line-rate": _rate(totals["covered_lines"], totals["lines"]),
            "branch-rate": _rate(totals["covered_branches"], totals["branches"]),
        }
    )
    ET.indent(document)
    stream = io.BytesIO()
    ET.ElementTree(document).write(stream, encoding="utf-8", xml_declaration=True)
    return stream.getvalue() + b"\n", totals, manifest


def export_report(
    root: Path, output: Path, *, expected_commit: str, run_id: str, run_attempt: str
) -> dict:
    root = root.resolve()
    if (
        not re.fullmatch(r"[0-9a-f]{40}", expected_commit)
        or _git(root, "rev-parse", "HEAD").decode().strip() != expected_commit
    ):
        raise ValueError("expected commit must equal the actual tested checkout commit")
    if not all(re.fullmatch(r"[0-9]+", value) for value in (run_id, run_attempt)):
        raise ValueError("run identity must contain decimal digits")
    if output.exists() or output.is_symlink():
        raise ValueError("artifact destination must not already exist")
    files, packages = {}, []
    for directory, package in SCOPES:
        measured, provenance = _package(root, expected_commit, directory, package)
        files.update(measured)
        packages.append(provenance)
    report, totals, manifest = _xml(files)
    if totals["lines"] == 0 or totals["covered_lines"] == 0:
        raise ValueError("coverage report contains no executable measured source")
    receipt = {
        "schema_version": 1,
        "source_commit": expected_commit,
        "source_tree": _git(root, "rev-parse", f"{expected_commit}^{{tree}}").decode().strip(),
        "run_id": run_id,
        "run_attempt": run_attempt,
        "report_sha256": _sha256(report),
        "scope": [item["scope"] for item in packages],
        "packages": packages,
        "files": manifest,
        "totals": totals,
    }
    output.mkdir(parents=True)
    (output / "coverage.xml").write_bytes(report)
    (output / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--expected-commit", required=True)
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", "0"))
    parser.add_argument("--run-attempt", default=os.environ.get("GITHUB_RUN_ATTEMPT", "0"))
    args = parser.parse_args()
    receipt = export_report(
        args.root,
        args.output,
        expected_commit=args.expected_commit,
        run_id=args.run_id,
        run_attempt=args.run_attempt,
    )
    if "GITHUB_OUTPUT" in os.environ:
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
            stream.write(
                f"source-sha={receipt['source_commit']}\nreport-sha256={receipt['report_sha256']}\n"
            )
            stream.write(f"receipt-sha256={_sha256((args.output / 'receipt.json').read_bytes())}\n")
    print(json.dumps({"source_commit": receipt["source_commit"], "totals": receipt["totals"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
