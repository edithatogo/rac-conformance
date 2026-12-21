"""Exercise the actual package measurements and the artifact-only publisher."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import textwrap
import xml.etree.ElementTree as ET
from pathlib import Path

import coverage
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[3]
SCOPES = (
    ("contracts/tools", "pic_contracts"),
    ("converters/fixtures", "pic_fixture_converters"),
)


def git(root: Path, *arguments: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *arguments], text=True).strip()


@pytest.fixture(scope="module")
def measured_template(tmp_path_factory):
    root = tmp_path_factory.mktemp("coverage-source")
    git(root, "init", "--quiet")
    git(root, "config", "user.name", "Coverage fixture")
    git(root, "config", "user.email", "coverage@example.invalid")
    # The production contract compares raw bytes with Git, including on Windows.
    git(root, "config", "core.autocrlf", "false")
    (root / ".gitignore").write_text(".coverage\n__pycache__/\n", encoding="utf-8")
    for directory, package in SCOPES:
        project = root / directory
        source = project / "src" / package
        source.mkdir(parents=True)
        (source / "__init__.py").write_text("", encoding="utf-8")
        (source / "shared.py").write_text(
            "def choose(\n    enabled: bool,\n) -> int:\n"
            "    if enabled:\n        return 1\n    return 0\n",
            encoding="utf-8",
        )
        (source / "unused.py").write_text(
            "# Parsed as source; exporting must never execute this module.\n"
            "raise RuntimeError('source must not execute during export')\n",
            encoding="utf-8",
        )
        (project / "pyproject.toml").write_text(
            f'[tool.coverage.run]\nbranch = true\nsource = ["{package}"]\n'
            "[tool.coverage.report]\nfail_under = 80\n",
            encoding="utf-8",
        )
        (project / "exercise.py").write_text(
            "import sys\nfrom pathlib import Path\n"
            "sys.path.insert(0, str(Path(__file__).parent / 'src'))\n"
            f"from {package}.shared import choose\nassert choose(True) == 1\n",
            encoding="utf-8",
        )
    git(root, "add", ".")
    git(root, "commit", "--quiet", "-m", "fixture: record measured source")
    return root


@pytest.fixture
def measured(tmp_path, measured_template):
    root = Path(shutil.copytree(measured_template, tmp_path / "source"))
    environment = {k: v for k, v in os.environ.items() if not k.startswith("COVERAGE_")}
    for directory, _ in SCOPES:
        subprocess.run(
            [sys.executable, "-I", "-m", "coverage", "run", "exercise.py"],
            cwd=root / directory,
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )
    return root


@pytest.fixture
def exporter():
    path = ROOT / "tools" / "coverage_report.py"
    spec = importlib.util.spec_from_file_location("rac_coverage_report", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def export(exporter, root: Path, destination: Path):
    return exporter.export_report(
        root,
        destination,
        expected_commit=git(root, "rev-parse", "HEAD"),
        run_id="123456",
        run_attempt="2",
    )


def test_real_package_reports_keep_duplicate_basenames_and_unexecuted_source(
    exporter, measured, tmp_path
):
    destination = tmp_path / "artifact"
    receipt = export(exporter, measured, destination)
    report = ET.parse(destination / "coverage.xml").getroot()
    files = {
        item.attrib["filename"]: item for item in report.findall("./packages/package/classes/class")
    }
    assert set(files) == {
        f"{directory}/src/{package}/{name}.py"
        for directory, package in SCOPES
        for name in ("__init__", "shared", "unused")
    }
    for directory, package in SCOPES:
        lines = files[f"{directory}/src/{package}/shared.py"].findall("./lines/line")
        assert {int(line.attrib["number"]) for line in lines} == {1, 4, 5, 6}
        branch = next(line for line in lines if line.attrib["number"] == "4")
        assert branch.attrib["condition-coverage"] == "50% (1/2)"
        assert branch.attrib["hits"] == "1"
        assert (
            files[f"{directory}/src/{package}/unused.py"].find("./lines/line").attrib["hits"] == "0"
        )
    assert receipt["totals"] == {
        "files": 6,
        "lines": 10,
        "covered_lines": 6,
        "branches": 4,
        "covered_branches": 2,
    }
    assert receipt["source_commit"] == git(measured, "rev-parse", "HEAD")
    assert receipt["source_tree"] == git(measured, "rev-parse", "HEAD^{tree}")
    assert receipt["run_id"] == "123456" and receipt["run_attempt"] == "2"
    assert (
        receipt["report_sha256"]
        == hashlib.sha256((destination / "coverage.xml").read_bytes()).hexdigest()
    )
    assert set(path.name for path in destination.iterdir()) == {"coverage.xml", "receipt.json"}
    assert json.loads((destination / "receipt.json").read_text()) == receipt


def test_historical_reports_cannot_enter_the_explicit_measurement(exporter, measured, tmp_path):
    (measured / "historical.json").write_text(
        '{"files":{"contracts/tools/src/pic_contracts/shared.py":{"executed_lines":[9999]}}}',
        encoding="utf-8",
    )
    receipt = export(exporter, measured, tmp_path / "artifact")
    assert receipt["totals"]["lines"] == 10


@pytest.mark.parametrize("change", ["changed", "untracked", "symlink"])
def test_source_must_be_regular_and_exactly_tracked(exporter, measured, tmp_path, change):
    source = measured / "contracts/tools/src/pic_contracts/shared.py"
    if change == "changed":
        source.write_text(source.read_text() + "changed = 1\n", encoding="utf-8")
    elif change == "untracked":
        source.with_name("untracked.py").write_text("untracked = 1\n", encoding="utf-8")
    else:
        target = tmp_path / "outside.py"
        target.write_bytes(source.read_bytes())
        source.unlink()
        source.symlink_to(target)
    with pytest.raises(ValueError, match="source|tracked|regular|symlink"):
        export(exporter, measured, tmp_path / "artifact")
    assert not (tmp_path / "artifact").exists()


def test_expected_revision_cannot_be_relabelled(exporter, measured, tmp_path):
    with pytest.raises(ValueError, match="commit"):
        exporter.export_report(
            measured,
            tmp_path / "artifact",
            expected_commit="0" * 40,
            run_id="123456",
            run_attempt="2",
        )


@pytest.mark.parametrize(
    "change", ["missing", "line_only", "outside_scope", "out_of_bounds", "empty"]
)
def test_invalid_native_database_is_rejected(exporter, measured, tmp_path, change):
    project = measured / "contracts/tools"
    database = project / ".coverage"
    data = coverage.CoverageData(basename=str(database))
    data.read()
    source = str(project / "src/pic_contracts/shared.py")
    if change == "missing":
        database.unlink()
    elif change == "line_only":
        empty_config = tmp_path / "empty.coveragerc"
        empty_config.write_text("", encoding="utf-8")
        environment = {k: v for k, v in os.environ.items() if not k.startswith("COVERAGE_")}
        subprocess.run(
            [
                sys.executable,
                "-I",
                "-m",
                "coverage",
                "run",
                f"--rcfile={empty_config}",
                "exercise.py",
            ],
            cwd=project,
            env=environment,
            check=True,
            capture_output=True,
        )
    elif change == "outside_scope":
        data.add_arcs({str(project / "exercise.py"): [(1, 2)]})
        data.write()
    elif change == "out_of_bounds":
        data.add_arcs({source: [(4, 10000)]})
        data.write()
    else:
        data.erase()
        data.add_arcs({source: []})
        data.write()
    with pytest.raises(ValueError, match="database|branch|scope|source|line|empty|measurement"):
        export(exporter, measured, tmp_path / "artifact")


def test_config_and_destination_are_fail_closed(exporter, measured, tmp_path):
    config = measured / "contracts/tools/pyproject.toml"
    config.write_text(config.read_text() + "show_missing = true\n", encoding="utf-8")
    with pytest.raises(ValueError, match="config|source|tracked"):
        export(exporter, measured, tmp_path / "artifact")
    git(measured, "checkout", "--", "contracts/tools/pyproject.toml")
    destination = tmp_path / "artifact"
    destination.mkdir()
    with pytest.raises((ValueError, FileExistsError)):
        export(exporter, measured, destination)


@pytest.fixture
def workflow():
    return yaml.load(
        (ROOT / ".github/workflows/quality.yml").read_text(encoding="utf-8"),
        Loader=yaml.BaseLoader,
    )


def test_native_gate_and_isolated_oidc_boundary(workflow):
    producer = workflow["jobs"]["full-check"]
    native = next(
        step for step in producer["steps"] if step.get("name") == "Run complete repository gate"
    )
    assert native["run"] == "make check"
    assert "continue-on-error" not in native and "if" not in native
    assert workflow["permissions"] == {"contents": "read"}
    assert "id-token" not in producer.get("permissions", {})
    publisher = workflow["jobs"]["publish-coverage"]
    assert publisher["permissions"] == {"contents": "read", "id-token": "write"}
    assert set(publisher["needs"]) == {"full-check", "workflow-lint", "workflow-security"}
    assert "head.repo.full_name == github.repository" in publisher["if"]
    actions = [step["uses"] for step in publisher["steps"] if "uses" in step]
    assert not any("checkout" in action or "setup-python" in action for action in actions)
    uploader = next(
        step for step in publisher["steps"] if step.get("uses", "").startswith("codecov/")
    )
    assert uploader["uses"] == "codecov/codecov-action@303a32d7a59b442fa8d48b6a1cc6825c09c847a5"
    inputs = uploader["with"]
    for key in (
        "use_oidc",
        "disable_search",
        "disable_file_fixes",
        "disable_telem",
        "disable_safe_directory",
        "fail_ci_if_error",
        "cleanup",
    ):
        assert inputs[key] == "true"
    assert inputs["plugins"] == "noop" and inputs["version"] == "v11.3.2"
    assert inputs["files"] == "${{ env.COVERAGE_ARTIFACT_DIR }}/coverage.xml"
    assert inputs["override_commit"] == "${{ needs.full-check.outputs.source-sha }}"
    assert inputs["root_dir"] == inputs["working-directory"] == "${{ env.COVERAGE_NETWORK_DIR }}"
    assert "runner." not in json.dumps(publisher.get("env", {}))


def verify_artifact(
    workflow, artifact: Path, receipt: dict, *, report_digest=None, receipt_digest=None
):
    step = next(
        step
        for step in workflow["jobs"]["publish-coverage"]["steps"]
        if step.get("name") == "Verify the exact data artifact"
    )
    script = step["run"]
    code = script.split("python - <<'PY'\n", 1)[1].rsplit("\nPY", 1)[0]
    network = artifact.parent / "network"
    environment = {
        **os.environ,
        "COVERAGE_ARTIFACT_DIR": str(artifact),
        "COVERAGE_NETWORK_DIR": str(network),
        "EXPECTED_COMMIT": receipt["source_commit"],
        "EXPECTED_REPORT_SHA256": report_digest
        or hashlib.sha256((artifact / "coverage.xml").read_bytes()).hexdigest(),
        "EXPECTED_RECEIPT_SHA256": receipt_digest
        or hashlib.sha256((artifact / "receipt.json").read_bytes()).hexdigest(),
        "GITHUB_RUN_ID": "123456",
        "GITHUB_RUN_ATTEMPT": "2",
    }
    return subprocess.run(
        [sys.executable, "-I", "-c", textwrap.dedent(code)],
        cwd=artifact.parent,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )


def test_actual_inline_verifier_accepts_only_data_and_creates_empty_network_root(
    exporter, measured, workflow, tmp_path
):
    artifact = tmp_path / "artifact"
    receipt = export(exporter, measured, artifact)
    result = verify_artifact(workflow, artifact, receipt)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "network").is_dir()
    assert list((tmp_path / "network").iterdir()) == []


@pytest.mark.parametrize(
    "change",
    [
        "digest",
        "revision",
        "attempt",
        "extra",
        "path",
        "totals",
        "dtd",
        "duplicate",
        "network_exists",
    ],
)
def test_actual_inline_verifier_rejects_tampered_or_ambiguous_artifacts(
    exporter, measured, workflow, tmp_path, change
):
    artifact = tmp_path / "artifact"
    receipt = export(exporter, measured, artifact)
    expected_receipt = dict(receipt)
    digest = None
    if change == "digest":
        digest = "0" * 64
    elif change == "revision":
        receipt["source_commit"] = "0" * 40
    elif change == "attempt":
        receipt["run_attempt"] = "1"
    elif change == "extra":
        (artifact / "historical.json").write_text("{}", encoding="utf-8")
    elif change == "path":
        text = (artifact / "coverage.xml").read_text()
        (artifact / "coverage.xml").write_text(
            text.replace("contracts/tools/src/pic_contracts/shared.py", "tests/shared.py")
        )
        receipt["report_sha256"] = hashlib.sha256(
            (artifact / "coverage.xml").read_bytes()
        ).hexdigest()
    elif change == "totals":
        receipt["totals"]["covered_lines"] += 1
    elif change == "dtd":
        report = artifact / "coverage.xml"
        report.write_text('<!DOCTYPE coverage [<!ENTITY value "text">]>\n' + report.read_text())
        receipt["report_sha256"] = hashlib.sha256(report.read_bytes()).hexdigest()
    elif change == "network_exists":
        (tmp_path / "network").mkdir()
    (artifact / "receipt.json").write_text(json.dumps(receipt), encoding="utf-8")
    if change == "duplicate":
        text = (artifact / "receipt.json").read_text()
        (artifact / "receipt.json").write_text(text[:-1] + ',"schema_version":1}', encoding="utf-8")
    result = verify_artifact(workflow, artifact, expected_receipt, report_digest=digest)
    assert result.returncode != 0, change
