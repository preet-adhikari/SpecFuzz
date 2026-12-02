from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from typing import Any, Callable, Iterator

from dotenv import dotenv_values
from pymongo import MongoClient
import pytest
import yaml


class AcceptanceAPIHandler(BaseHTTPRequestHandler):
    """Deterministic local HTTP server for SpecFuzz acceptance tests."""

    def log_message(self, format: str, *args: Any) -> None:
        return

    def _send_json(self, status_code: int, payload: Any) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/items":
            self._send_json(200, [{"id": 1, "name": "widget", "count": 5}])
            return

        self._send_json(404, {"error": "Not found"})

    def do_POST(self) -> None:
        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b""

        if self.path == "/defect":
            self._send_json(500, {"error": "Simulated server crash"})
            return

        if self.path == "/items":
            try:
                data = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._send_json(400, {"error": "Invalid JSON body"})
                return

            if not isinstance(data, dict):
                self._send_json(400, {"error": "Payload must be a JSON object"})
                return

            name = data.get("name")
            count = data.get("count")
            valid_name = isinstance(name, str) and len(name) > 0
            valid_count = isinstance(count, int) and not isinstance(count, bool)

            if valid_name and valid_count:
                self._send_json(201, {"id": 2, "name": name, "count": count})
            else:
                self._send_json(400, {"error": "Missing or invalid required fields"})
            return

        self._send_json(404, {"error": "Not found"})


@pytest.fixture
def local_api_server() -> Iterator[str]:
    """Spin up a real local HTTP server on a port and tear it down."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), AcceptanceAPIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def temp_spec_file(tmp_path: Path, local_api_server: str) -> Path:
    """Write a temporary OpenAPI 3.0.3 spec targeting the local acceptance server."""
    spec_data = {
        "openapi": "3.0.3",
        "info": {
            "title": "SpecFuzz Acceptance Test API",
            "version": "1.0.0",
        },
        "servers": [{"url": local_api_server}],
        "paths": {
            "/items": {
                "get": {
                    "summary": "List items",
                    "responses": {
                        "200": {"description": "OK"},
                    },
                },
                "post": {
                    "summary": "Create an item",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["name", "count"],
                                    "properties": {
                                        "name": {"type": "string"},
                                        "count": {"type": "integer"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {
                        "201": {"description": "Created"},
                        "400": {"description": "Bad Request"},
                    },
                },
            },
            "/defect": {
                "post": {
                    "summary": "Trigger a reproducible server defect",
                    "requestBody": {
                        "required": True,
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["message"],
                                    "properties": {
                                        "message": {"type": "string"},
                                    },
                                }
                            }
                        },
                    },
                    "responses": {
                        "200": {"description": "Expected success, but server returns 500"},
                    },
                },
            },
        },
    }

    spec_path = tmp_path / "api_spec.yaml"
    spec_path.write_text(yaml.safe_dump(spec_data, sort_keys=False), encoding="utf-8")
    return spec_path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SPEC_FUZZ_SCRIPT = PROJECT_ROOT / "spec_fuzz.py"
ACCEPTANCE_DB_NAME = "specfuzz_acceptance_test"


@pytest.fixture
def isolated_env(tmp_path: Path) -> Iterator[dict[str, str]]:
    """Build an isolated subprocess environment and drop the acceptance DB on teardown."""
    dotenv_vars = dotenv_values(PROJECT_ROOT / ".env")
    mongo_url = (
        os.environ.get("MONGODB_DATABASE_URL")
        or dotenv_vars.get("MONGODB_DATABASE_URL")
        or "mongodb://admin:secretpassword@localhost:27017/"
    )

    file_storage_dir = tmp_path / "file_storage"
    file_storage_dir.mkdir(parents=True, exist_ok=True)

    env = os.environ.copy()
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = (
        f"{PROJECT_ROOT}{os.pathsep}{existing_pythonpath}"
        if existing_pythonpath
        else str(PROJECT_ROOT)
    )
    env["FILE_STORAGE_BASE_DIRECTORY"] = str(file_storage_dir)
    env["MONGODB_DATABASE_URL"] = mongo_url
    env["MONGODB_DATABASE_NAME"] = ACCEPTANCE_DB_NAME

    try:
        yield env
    finally:
        client = MongoClient(mongo_url, serverSelectionTimeoutMS=2000)
        try:
            client.drop_database(ACCEPTANCE_DB_NAME)
        finally:
            client.close()


@pytest.fixture
def run_specfuzz_cli(
    tmp_path: Path, isolated_env: dict[str, str]
) -> Callable[[list[str], Path | None], subprocess.CompletedProcess[str]]:
    """Return a helper that runs spec_fuzz.py in an isolated working directory."""

    def _run(
        args: list[str], workdir: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        target_dir = workdir if workdir is not None else tmp_path
        target_dir.mkdir(parents=True, exist_ok=True)

        return subprocess.run(
            [sys.executable, str(SPEC_FUZZ_SCRIPT), *args],
            cwd=target_dir,
            env=isolated_env,
            capture_output=True,
            text=True,
            timeout=60,
        )

    return _run
