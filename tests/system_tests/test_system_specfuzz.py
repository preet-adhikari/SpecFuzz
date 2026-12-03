import csv
import json
import os
from pathlib import Path
from typing import Any

from reporting_module.reporting_strategy.csv_reporting_strategy import (
    CSVReportingStrategy,
)
from reporting_module.reporting_strategy.json_reporting_strategy import (
    JSONReportingStrategy,
)
from spec_factory import SpecFactory
from test_generator.fuzzing_strategy import (
    HappyPathStrategy,
    MissingRequiredFieldsStrategy,
    TypeMismatchStrategy,
)
from test_generator.test_generator import TestGenerator
from test_orchestrator.security_injector import SecurityInjector
from test_orchestrator.test_orchestrator import TestOrchestrator
from test_results_storage.storage_factory.base import StorageFactory


def write_spec(tmp_path: Path, base_url: str, paths: dict[str, Any]) -> Path:
    """Writes a minimal OpenAPI 3.0 JSON spec into tmp_path."""
    spec = {
        "openapi": "3.0.0",
        "info": {"title": "SpecFuzz System Test API", "version": "1.0.0"},
        "servers": [{"url": base_url}],
        "paths": paths,
    }
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    return spec_path


def run_specfuzz(
    spec_path: Path,
    strategy: Any,
    seed: int = 42,
):
    """Runs SpecFuzz end-to-end with real HTTP, file storage, and MongoDB."""
    parser = SpecFactory.peek_parser_type(str(spec_path))
    parsed_data = parser.parse()

    generator = TestGenerator(strategy, seed)
    test_suite = generator.generate_test_cases(parsed_data)

    config = {
        "base_directory": os.getenv("FILE_STORAGE_BASE_DIRECTORY"),
        "connection_url": os.getenv("MONGODB_DATABASE_URL"),
        "database_name": os.getenv("MONGODB_DATABASE_NAME", "specfuzz_test_db"),
    }
    active_storage = StorageFactory.get_storage("all", config)
    security_injector = SecurityInjector()

    orchestrator = TestOrchestrator(
        test_suite=test_suite,
        seed=seed,
        storage_strategy=active_storage,
        security_injector=security_injector,
    )
    return orchestrator.execute_tests()


def test_st01_specfuzz_validates_compliant_endpoint(local_server, tmp_path):
    """ST-01: SpecFuzz validates a compliant endpoint and passes (FR-1..FR-4)."""
    # Arrange
    paths = {
        "/items": {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["status"],
                                    "properties": {
                                        "status": {"type": "string"},
                                    },
                                }
                            }
                        },
                    }
                }
            }
        }
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # Act
    final_test_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)

    assert len(local_server.received_requests) == 1
    assert local_server.received_requests[0]["method"] == "GET"
    assert local_server.received_requests[0]["path"] == "/items"

    # Assert 2: SpecFuzz summary and endpoint detail match ST-01 criteria
    assert final_test_data.total_endpoints == 1
    assert final_test_data.crash_count == 0
    assert final_test_data.passed_percentage == 100.0
    assert final_test_data.random_seed == 42
    assert len(final_test_data.test_case_details) == 1

    detail = final_test_data.test_case_details[0]
    assert detail.response_status_code == "200"
    assert detail.validation_passed is True
    assert detail.validation_context == []

    # Assert 3: Run log file was written inside tmp_path
    jsonl_files = list(tmp_path.rglob("*.jsonl"))
    assert len(jsonl_files) >= 1


def test_st02_specfuzz_detects_response_type_mismatch(local_server, tmp_path):
    """ST-02: SpecFuzz detects a response schema type mismatch (FR-4)."""
    # Arrange
    paths = {
        "/users/1": {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["user_id"],
                                    "properties": {
                                        "user_id": {"type": "integer"},
                                    },
                                }
                            }
                        },
                    }
                }
            }
        }
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # Act
    final_test_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)

    assert len(local_server.received_requests) == 1
    assert local_server.received_requests[0]["method"] == "GET"
    assert local_server.received_requests[0]["path"] == "/users/1"

    assert final_test_data.total_endpoints == 1
    assert final_test_data.crash_count == 0
    assert final_test_data.passed_percentage == 0.0
    assert len(final_test_data.test_case_details) == 1

    detail = final_test_data.test_case_details[0]
    assert detail.response_status_code == "200"
    assert detail.validation_passed is False
    assert len(detail.validation_context) > 0
    assert any("user_id" in str(error) for error in detail.validation_context)


def test_st03_specfuzz_logs_crash_and_continues(local_server, tmp_path):
    """ST-03: SpecFuzz logs a server crash and continues testing remaining endpoints (FR-3, FR-5)."""

    # Arrange
    paths = {
        "/broken": {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {
                                        "status": {"type": "string"},
                                    },
                                }
                            }
                        },
                    }
                }
            }
        },
        "/healthy": {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["status"],
                                    "properties": {
                                        "status": {"type": "string"},
                                    },
                                }
                            }
                        },
                    }
                }
            }
        },
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # Act
    final_test_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)

    # Assert - Server received requests for both endpoints (with retries on /broken)
    received_paths = {req["path"] for req in local_server.received_requests}
    assert received_paths == {"/broken", "/healthy"}
    assert len(local_server.received_requests) > 2

    # Run summary reflects 1 crash, 1 pass (50%)
    assert final_test_data.total_endpoints == 2
    assert final_test_data.crash_count == 1
    assert final_test_data.passed_percentage == 50.0
    assert len(final_test_data.test_case_details) == 2

    broken_path_detail = next(
        d for d in final_test_data.test_case_details if d.endpoint.endswith("/broken")
    )
    healthy_path_detail = next(
        d for d in final_test_data.test_case_details if d.endpoint.endswith("/healthy")
    )

    assert broken_path_detail.response_status_code == "502"
    assert broken_path_detail.validation_passed is False

    assert healthy_path_detail.response_status_code == "200"
    assert healthy_path_detail.validation_passed is True


def test_st04_specfuzz_omits_required_field_and_classifies_responses(
    local_server, tmp_path
):
    """ST-04: SpecFuzz omits a required field and classifies server responses (FR-2, FR-4, FR-5)."""

    # Arrange - Shared OpenAPI spec with a required field
    paths = {
        "/users": {
            "post": {
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["username"],
                                "properties": {
                                    "username": {"type": "string"},
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                    "400": {"description": "Bad Request"},
                },
            }
        }
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # --- Run A: Server properly rejects missing field with 400 ---
    run_a_data = run_specfuzz(spec_path, MissingRequiredFieldsStrategy(), seed=42)

    assert len(local_server.received_requests) == 1
    req_a = local_server.received_requests[0]
    assert req_a["method"] == "POST"
    assert req_a["path"] == "/users"
    assert isinstance(req_a["body"], dict)
    assert "username" not in req_a["body"]

    assert run_a_data.total_endpoints == 1
    assert run_a_data.crash_count == 0
    assert run_a_data.passed_percentage == 100.0
    detail_a = run_a_data.test_case_details[0]
    assert detail_a.response_status_code == "400"
    assert detail_a.validation_passed is True

    # --- Reset between runs and reconfigure server for Run B (200 OK) ---
    local_server.received_requests.clear()
    local_server.route_table[("POST", "/users")] = (200, {"status": "ok"})

    # --- Run B: Server wrongly accepts missing field with 200 ---
    run_b_data = run_specfuzz(spec_path, MissingRequiredFieldsStrategy(), seed=42)

    assert len(local_server.received_requests) == 1
    req_b = local_server.received_requests[0]
    assert req_b["method"] == "POST"
    assert req_b["path"] == "/users"
    assert isinstance(req_b["body"], dict)
    assert "username" not in req_b["body"]

    assert run_b_data.total_endpoints == 1
    assert run_b_data.crash_count == 0
    assert run_b_data.passed_percentage == 0.0
    detail_b = run_b_data.test_case_details[0]
    assert detail_b.response_status_code == "200"
    assert detail_b.validation_passed is False


def test_st05_specfuzz_corrupts_field_type_and_classifies_responses(
    local_server, tmp_path
):
    """ST-05: SpecFuzz corrupts a field type and classifies server responses (FR-2, FR-4, FR-5)."""

    # Arrange
    paths = {
        "/users": {
            "post": {
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["username"],
                                "properties": {
                                    "username": {"type": "string"},
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                    "400": {"description": "Bad Request"},
                },
            }
        }
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # --- Run A: Server properly rejects corrupted type with 400 ---
    run_a_data = run_specfuzz(spec_path, TypeMismatchStrategy(), seed=42)

    assert len(local_server.received_requests) == 1
    req_a = local_server.received_requests[0]
    assert req_a["method"] == "POST"
    assert req_a["path"] == "/users"
    assert isinstance(req_a["body"], dict)
    assert "username" in req_a["body"]
    assert not isinstance(req_a["body"]["username"], str)

    assert run_a_data.total_endpoints == 1
    assert run_a_data.crash_count == 0
    assert run_a_data.passed_percentage == 100.0
    detail_a = run_a_data.test_case_details[0]
    assert detail_a.response_status_code == "400"
    assert detail_a.validation_passed is True

    # --- Reset between runs and reconfigure server for Run B (500) ---
    local_server.received_requests.clear()
    local_server.route_table[("POST", "/users")] = (
        500,
        {"error": "Internal Server Error"},
    )

    # --- Run B: Server crashes with 500 on corrupted type ---
    run_b_data = run_specfuzz(spec_path, TypeMismatchStrategy(), seed=42)

    assert len(local_server.received_requests) == 1
    req_b = local_server.received_requests[0]
    assert req_b["method"] == "POST"
    assert req_b["path"] == "/users"
    assert isinstance(req_b["body"], dict)
    assert "username" in req_b["body"]
    assert not isinstance(req_b["body"]["username"], str)

    assert run_b_data.total_endpoints == 1
    assert run_b_data.crash_count == 1
    assert run_b_data.passed_percentage == 0.0
    detail_b = run_b_data.test_case_details[0]
    assert detail_b.response_status_code == "500"
    assert detail_b.validation_passed is False


def test_st06_specfuzz_persists_failure_metadata_across_file_and_database_storage(
    local_server, tmp_path, isolated_env
):
    """ST-06: SpecFuzz persists failure metadata to JSONL and MongoDB (FR-6)."""

    # Arrange - POST /orders (conftest.py already maps this to 500 {"error": "db crash"})
    paths = {
        "/orders": {
            "post": {
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["item"],
                                "properties": {
                                    "item": {"type": "string"},
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                },
            }
        }
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # Act
    final_test_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)
    run_id = final_test_data.test_run_id

    assert len(local_server.received_requests) == 1
    sent_payload = local_server.received_requests[0]["body"]

    # --- Assert Layer 1: Local JSONL File Storage ---
    run_file = tmp_path / f"run_{run_id}.jsonl"
    assert run_file.exists()

    lines = [
        json.loads(line)
        for line in run_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(lines) == 2

    jsonl_meta, jsonl_result = lines[0], lines[1]
    assert jsonl_meta["test_run_id"] == run_id
    assert jsonl_meta["random_seed"] == 42
    assert "timestamp" in jsonl_meta

    jsonl_job = jsonl_result["job"]
    jsonl_exec = jsonl_result["execution_result"]

    assert jsonl_result["validation_result_status"] is False
    assert jsonl_exec["status_code"] == 500
    assert "db crash" in str(jsonl_exec["response_body"])
    assert jsonl_exec["response_time"] >= 0
    assert jsonl_job["test_case"]["endpoint"].endswith("/orders")
    assert jsonl_job["test_case"]["method"] == "POST"
    assert jsonl_job["test_case"]["payload"] == sent_payload
    assert jsonl_job["tries"] == 1

    # --- Assert Layer 2: MongoDB Storage (specfuzz_test_db) ---
    test_runs = list(isolated_env["test_runs"].find({}))
    validation_results = list(isolated_env["validation_results"].find({}))

    assert len(test_runs) == 1
    assert len(validation_results) == 1

    mongo_meta = test_runs[0]
    mongo_result = validation_results[0]

    assert mongo_meta["test_run_id"] == run_id
    assert mongo_result["test_run_id"] == run_id
    assert mongo_meta["random_seed"] == 42
    assert "timestamp" in mongo_meta

    mongo_job = mongo_result["job"]
    mongo_exec = mongo_result["execution_result"]

    assert mongo_result["validation_result_status"] is False
    assert mongo_exec["status_code"] == 500
    assert "db crash" in str(mongo_exec["response_body"])
    assert mongo_exec["response_time"] >= 0
    assert mongo_job["test_case"]["endpoint"].endswith("/orders")
    assert mongo_job["test_case"]["method"] == "POST"
    assert mongo_job["test_case"]["payload"] == sent_payload
    assert mongo_job["tries"] == 1


def test_st07_specfuzz_exports_valid_json_and_csv_reports(local_server, tmp_path):
    """ST-07: SpecFuzz exports valid JSON and CSV summary reports (FR-8)."""

    # Arrange - Mixed run: GET /items (200) and POST /orders (500 from conftest.py)
    local_server.route_table[("GET", "/items")] = (200, {"items": []})

    paths = {
        "/items": {
            "get": {
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["items"],
                                    "properties": {
                                        "items": {"type": "array"},
                                    },
                                }
                            }
                        },
                    }
                }
            }
        },
        "/orders": {
            "post": {
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["item"],
                                "properties": {
                                    "item": {"type": "string"},
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                },
            }
        },
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    json_dir = tmp_path / "json_reports"
    csv_dir = tmp_path / "csv_reports"

    # Act - Run SpecFuzz and generate both reports
    final_test_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)
    run_id = final_test_data.test_run_id

    JSONReportingStrategy(str(json_dir)).generate_report(final_test_data)
    CSVReportingStrategy(str(csv_dir)).generate_report(final_test_data)

    # --- Assert Layer 1: JSON Report ---
    json_file = json_dir / f"{run_id}.json"
    assert json_file.exists()
    assert json_file.stat().st_size > 0

    json_data = json.loads(json_file.read_text(encoding="utf-8"))
    assert json_data["test_run_id"] == run_id
    assert json_data["total_endpoints"] == 2
    assert json_data["crash_count"] == 1
    assert json_data["passed_percentage"] == 50.0
    assert len(json_data["test_case_details"]) == 2

    orders_json = next(
        d for d in json_data["test_case_details"] if d["endpoint"].endswith("/orders")
    )
    assert orders_json["method"] == "POST"
    assert str(orders_json["response_status_code"]) == "500"
    assert orders_json["validation_passed"] is False

    # --- Assert Layer 2: CSV Report ---
    csv_file = csv_dir / f"{run_id}.csv"
    assert csv_file.exists()
    assert csv_file.stat().st_size > 0

    with csv_file.open(mode="r", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))

    assert len(rows) == 2

    items_row = next(r for r in rows if r["endpoint"].endswith("/items"))
    orders_row = next(r for r in rows if r["endpoint"].endswith("/orders"))

    assert items_row["method"] == "GET"
    assert items_row["response_status_code"] == "200"
    assert items_row["validation_passed"] == "True"

    assert orders_row["method"] == "POST"
    assert orders_row["response_status_code"] == "500"
    assert orders_row["validation_passed"] == "False"


def test_st08_specfuzz_reproduces_identical_requests_and_outcomes_with_same_seed(
    local_server, tmp_path
):
    """ST-08: SpecFuzz reproduces identical requests and outcomes with the same seed (NFR-4)."""

    # Arrange - POST /products returning 201 Created
    local_server.route_table[("POST", "/products")] = (201, {"created": True})

    paths = {
        "/products": {
            "post": {
                "requestBody": {
                    "required": True,
                    "content": {
                        "application/json": {
                            "schema": {
                                "type": "object",
                                "required": ["name", "price"],
                                "properties": {
                                    "name": {"type": "string"},
                                    "price": {"type": "number"},
                                },
                            }
                        }
                    },
                },
                "responses": {
                    "201": {"description": "Created"},
                },
            }
        }
    }
    spec_path = write_spec(tmp_path, local_server.base_url, paths)

    # Act - Run 1 with seed = 42
    run_1_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)
    assert len(local_server.received_requests) == 1
    req_1 = local_server.received_requests[0]

    # Reset server request log between runs
    local_server.received_requests.clear()

    # Act - Run 2 with the exact same spec and seed = 42
    run_2_data = run_specfuzz(spec_path, HappyPathStrategy(), seed=42)
    assert len(local_server.received_requests) == 1
    req_2 = local_server.received_requests[0]

    # Assert - Confirm payload is non-empty
    assert isinstance(req_1["body"], dict)
    assert "name" in req_1["body"] and isinstance(req_1["body"]["name"], str)
    assert "price" in req_1["body"] and isinstance(req_1["body"]["price"], (int, float))

    # Assert - Both runs produced identical requests
    assert req_1["method"] == req_2["method"] == "POST"
    assert req_1["path"] == req_2["path"] == "/products"
    assert req_1["body"] == req_2["body"]

    # Assert - Both runs produced identical validation outcomes
    detail_1 = run_1_data.test_case_details[0]
    detail_2 = run_2_data.test_case_details[0]
    assert detail_1.response_status_code == detail_2.response_status_code == "201"
    assert detail_1.validation_passed is True
    assert detail_2.validation_passed is True
