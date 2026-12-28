from pathlib import Path

import yaml

from tools.repo_audit import LEGACY_ID_PATHS, audit_manuscript, audit_repository, markdown_links
from tools.paper_artifacts import summary


def test_markdown_links_extract_targets() -> None:
    assert markdown_links("See [local](../x.md) and [web](https://example.com).") == [
        "../x.md",
        "https://example.com",
    ]


def test_audit_rejects_unsupported_claim_and_broken_link(tmp_path: Path) -> None:
    manuscript = tmp_path / "paper.md"
    manuscript.write_text(
        "## Abstract\n100% differential testing parity\n"
        "## Data and code availability\n[missing](missing.md)\n## Limitations\n",
        encoding="utf-8",
    )
    errors = audit_manuscript(manuscript)
    assert any("overstates" in error for error in errors)
    assert any("broken local link" in error for error in errors)


def test_workflows_keep_triggers_at_top_level() -> None:
    workflows = Path(".github/workflows").glob("*.yml")
    for workflow in workflows:
        document = yaml.load(workflow.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        assert "on" in document, f"{workflow} has no trigger block"
        assert "pull_request" not in document.get("concurrency", {}), (
            f"{workflow} nests pull_request under concurrency"
        )


def test_legacy_repository_urls_are_limited_to_persistent_ids() -> None:
    errors = audit_repository()
    assert not [error for error in errors if "legacy repository URL" in error]
    assert all(path.exists() for path in LEGACY_ID_PATHS)


def test_paper_summary_is_deterministic(tmp_path: Path) -> None:
    source = tmp_path / "results.jsonl"
    source.write_text(
        '{"agreement": true, "classification": "agreement"}\n'
        '{"agreement": false, "classification": "engine_gap"}\n',
        encoding="utf-8",
    )
    rendered = summary(source, "Example")
    assert "| Cases | 2 |" in rendered
    assert "| `engine_gap` | 1 |" in rendered


def test_maintenance_proposes_only_on_an_explicit_owner_request() -> None:
    caller = Path(".github/workflows/local-agent-maintenance.yml")
    workflow = yaml.load(caller.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    assert set(workflow["on"]) == {"workflow_dispatch"}
    inputs = workflow["on"]["workflow_dispatch"]["inputs"]
    assert inputs["dry_run"]["default"] == "true"
    assert inputs["allow_write_branch"]["default"] == "false"
    assert workflow["permissions"] == {}
    assert set(workflow["jobs"]) == {"maintain"}
    job = workflow["jobs"]["maintain"]
    assert job["if"] == (
        "github.event.repository.private == false && "
        "github.repository_owner_id == '15080672' && "
        "github.actor_id == github.repository_owner_id && "
        "github.triggering_actor == github.repository_owner && "
        "github.ref == format('refs/heads/{0}', github.event.repository.default_branch)"
    )
    pin = "06cbb4d763719f0ef00ea22b519c9f496482b8de"
    assert job["uses"] == (
        f"edithatogo/repository-standards/.github/workflows/local-agent-maintenance.yml@{pin}"
    )
    assert "secrets" not in job
    assert job["permissions"] == {
        "contents": "write",
        "issues": "read",
        "pull-requests": "read",
    }
    options = job["with"]
    assert options["standards_ref"] == pin
    assert options["dry_run"] == "${{ inputs.dry_run != false }}"
    assert options["allow_write_branch"] == "${{ inputs.allow_write_branch == true }}"
    assert "allow_write_pr" not in options
