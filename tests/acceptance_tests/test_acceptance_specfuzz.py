import csv
import json
from pathlib import Path
from typing import Any

import pytest
import requests


def _load_single_json_report(workdir: Path) -> dict[str, Any]:
    """Locate and parse the single JSON report generated in a run directory."""
    json_files = list((workdir / "json_reports").glob("*.json"))
    assert len(json_files) == 1, f"Expected 1 JSON report, found {len(json_files)}"
    return json.loads(json_files[0].read_text(encoding="utf-8"))


def _extract_case_signatures(
    report_data: dict[str, Any],
) -> list[tuple[str, str, Any]]:
    """Extract ordered (method, endpoint, payload) tuples for seed comparison."""
    return [
        (case["method"], case["endpoint"], case["payload"])
        for case in report_data["test_case_details"]
    ]


def test_at01_cli_fuzzing_workflow(temp_spec_file: Path, run_specfuzz_cli) -> None:
    """
    AT-01 (AC1):
    Given a valid OpenAPI 3.x spec targeting a running local API,
    When the tester runs SpecFuzz with --reports cli json pdf csv,
    Then the CLI completes with exit code 0 and no unhandled Python traceback.
    """
    result = run_specfuzz_cli(
        [str(temp_spec_file), "--reports", "cli", "json", "pdf", "csv"]
    )

    assert result.returncode == 0, (
        f"CLI failed with code {result.returncode}.\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    assert "Traceback (most recent call last):" not in result.stdout
    assert "Traceback (most recent call last):" not in result.stderr


def test_at02_review_generated_reports(
    tmp_path: Path, temp_spec_file: Path, run_specfuzz_cli
) -> None:
    """
    AT-02 (AC2):
    Given SpecFuzz completes with --reports cli json pdf csv,
    When the tester inspects stdout and the output directories,
    Then CLI output, JSON, CSV, and PDF reports all exist and are readable.
    """
    result = run_specfuzz_cli(
        [str(temp_spec_file), "--reports", "cli", "json", "pdf", "csv"]
    )
    assert result.returncode == 0, f"CLI failed:\n{result.stderr}"

    # 1. CLI report on stdout
    assert "Test Run Results Overview" in result.stdout
    assert "Random Seed" in result.stdout

    # 2. JSON report
    json_data = _load_single_json_report(tmp_path)
    assert "test_run_id" in json_data
    assert isinstance(json_data["random_seed"], int)
    assert len(json_data["test_case_details"]) > 0

    # 3. CSV report
    csv_files = list((tmp_path / "csv_reports").glob("*.csv"))
    assert len(csv_files) == 1, f"Expected 1 CSV report, found {len(csv_files)}"
    with csv_files[0].open("r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        rows = list(reader)
        assert reader.fieldnames is not None
        for required_col in (
            "endpoint",
            "method",
            "response_status_code",
            "payload",
            "validation_passed",
        ):
            assert required_col in reader.fieldnames
        assert len(rows) == len(json_data["test_case_details"])

    # 4. PDF report
    pdf_files = list((tmp_path / "pdf_reports").glob("*.pdf"))
    assert len(pdf_files) == 1, f"Expected 1 PDF report, found {len(pdf_files)}"
    pdf_bytes = pdf_files[0].read_bytes()
    assert len(pdf_bytes) > 0
    assert pdf_bytes.startswith(b"%PDF")


def test_at03_reproduce_defect_from_csv(
    tmp_path: Path,
    local_api_server: str,
    temp_spec_file: Path,
    run_specfuzz_cli,
) -> None:
    """
    AT-03 (AC3):
    Given the local API has a defect endpoint returning HTTP 500,
    When the tester extracts the failed row from the CSV report and replays it
    with an external HTTP client,
    Then the server reproduces the same HTTP 500 failure.
    """
    result = run_specfuzz_cli(
        [str(temp_spec_file), "--reports", "cli", "json", "pdf", "csv"]
    )
    assert result.returncode == 0, f"CLI failed:\n{result.stderr}"

    csv_files = list((tmp_path / "csv_reports").glob("*.csv"))
    assert len(csv_files) == 1

    with csv_files[0].open("r", encoding="utf-8", newline="") as csv_file:
        rows = list(csv.DictReader(csv_file))

    failed_500_rows = [
        row for row in rows if str(row["response_status_code"]).strip() == "500"
    ]
    assert len(failed_500_rows) > 0, "Expected at least one HTTP 500 failure row in CSV"

    target_row = failed_500_rows[0]
    method = target_row["method"].strip().upper()
    raw_endpoint = target_row["endpoint"].strip()
    url = (
        raw_endpoint
        if raw_endpoint.startswith(("http://", "https://"))
        else f"{local_api_server.rstrip('/')}/{raw_endpoint.lstrip('/')}"
    )

    payload = json.loads(target_row["payload"]) if target_row["payload"] else None
    raw_headers = (
        json.loads(target_row["request_headers"])
        if target_row["request_headers"]
        else {}
    )
    safe_headers = {
        k: v
        for k, v in raw_headers.items()
        if k.lower() not in {"host", "content-length"}
    }

    replay_response = requests.request(
        method=method,
        url=url,
        headers=safe_headers,
        json=payload,
        timeout=5,
    )

    assert replay_response.status_code == 500


@pytest.mark.parametrize(
    ("use_same_seed", "should_match"),
    [
        pytest.param(True, True, id="same_seed_matches"),
        pytest.param(False, False, id="different_seed_differs"),
    ],
)
def test_at04_deterministic_seed_replay(
    tmp_path: Path,
    temp_spec_file: Path,
    run_specfuzz_cli,
    use_same_seed: bool,
    should_match: bool,
) -> None:
    """
    AT-04 (AC4):
    Given a completed run that records its random seed,
    When the tester replays SpecFuzz with the same seed vs. a different seed,
    Then the same seed reproduces identical payloads and a different seed differs.
    """
    initial_dir = tmp_path / "run_initial"
    replay_dir = tmp_path / "run_replay"

    initial_run = run_specfuzz_cli(
        [str(temp_spec_file), "--reports", "json"], workdir=initial_dir
    )
    assert initial_run.returncode == 0, f"Initial run failed:\n{initial_run.stderr}"

    initial_data = _load_single_json_report(initial_dir)
    extracted_seed = int(initial_data["random_seed"])
    replay_seed = extracted_seed if use_same_seed else extracted_seed + 1

    replay_run = run_specfuzz_cli(
        [str(temp_spec_file), "--seed", str(replay_seed), "--reports", "json"],
        workdir=replay_dir,
    )
    assert replay_run.returncode == 0, f"Replay run failed:\n{replay_run.stderr}"

    replay_data = _load_single_json_report(replay_dir)
    initial_cases = _extract_case_signatures(initial_data)
    replay_cases = _extract_case_signatures(replay_data)

    if should_match:
        assert replay_cases == initial_cases
    else:
        assert replay_cases != initial_cases


def test_at05_cli_help_output(run_specfuzz_cli) -> None:
    """
    AT-05a (AC5 - Usability):
    When a user invokes spec_fuzz.py --help,
    Then the CLI exits 0 and documents required arguments and options clearly.
    """
    result = run_specfuzz_cli(["--help"])

    assert result.returncode == 0
    assert "spec_file" in result.stdout
    assert "--reports" in result.stdout
    assert "--seed" in result.stdout


def test_at05_missing_spec_file_error(run_specfuzz_cli) -> None:
    """
    AT-05b (AC5 - Usability):
    When a user passes a non-existent spec file,
    Then the CLI exits non-zero with a clear plain-English error and no traceback.
    """
    result = run_specfuzz_cli(["nonexistent_spec.yaml"])

    assert result.returncode != 0
    assert "not found" in result.stdout.lower()
    assert "Traceback (most recent call last):" not in result.stdout
    assert "Traceback (most recent call last):" not in result.stderr
