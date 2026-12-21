from pathlib import Path

from pic_contracts.schema_utils import CONTRACTS_ROOT, load_json, validator_for
from pic_contracts.traces import _step_path, _step_sources

BASE = CONTRACTS_ROOT / "pic-traces" / "0.1.0" / "examples"


def test_valid_traces_validate() -> None:
    validator = validator_for("pic-traces")
    for path in sorted((BASE / "valid").glob("*.json")):
        validator.validate(load_json(path))


def test_invalid_traces_fail_for_intended_reason() -> None:
    validator = validator_for("pic-traces")
    expected: dict[str, tuple[Path, str]] = {
        "bad-kind.json": (Path("steps/0/kind"), "is not one of"),
        "missing-conforms-to.json": (Path(), "is a required property"),
        "bad-parameter-version.json": (
            Path("steps/0/parameterVersions/0"),
            "is a required property",
        ),
    }
    for filename, (error_path, message) in expected.items():
        errors = list(validator.iter_errors(load_json(BASE / "invalid" / filename)))
        assert errors
        assert any(Path(*map(str, error.path)) == error_path for error in errors)
        assert any(message in error.message for error in errors)


def test_step_sources() -> None:
    # Happy path: valid stepId and sourceRefs
    trace = {
        "steps": [
            {"stepId": "step1", "sourceRefs": ["ref1", "ref2"]},
            {"stepId": "step2", "sourceRefs": ["ref3"]},
        ]
    }
    assert _step_sources(trace) == [
        ("step1", ("ref1", "ref2")),
        ("step2", ("ref3",)),
    ]

    # Edge case: empty trace
    assert _step_sources({}) == []

    # Edge case: trace missing steps key
    assert _step_sources({"otherKey": "value"}) == []

    # Edge case: step missing stepId or sourceRefs
    trace_missing = {
        "steps": [
            {"sourceRefs": ["ref1"]},  # missing stepId
            {"stepId": "step2"},  # missing sourceRefs
            {},  # missing both
        ]
    }
    assert _step_sources(trace_missing) == [
        ("", ("ref1",)),
        ("step2", ()),
        ("", ()),
    ]


def test_step_path() -> None:
    assert _step_path({}) == []
    assert _step_path({"steps": []}) == []
    assert _step_path({"steps": [{}]}) == [("", ())]
    assert _step_path({"steps": [{"stepId": "step1"}]}) == [("step1", ())]
    assert _step_path({"steps": [{"stepId": "step1", "parameterVersions": [{}]}]}) == [
        ("step1", (("", ""),))
    ]
    assert _step_path(
        {
            "steps": [
                {
                    "stepId": "step1",
                    "parameterVersions": [{"id": "param1", "effectiveFrom": "2023-01-01"}],
                }
            ]
        }
    ) == [("step1", (("param1", "2023-01-01"),))]
