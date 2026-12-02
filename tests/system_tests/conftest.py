import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any
from urllib.parse import urlparse

import pytest
from dotenv import load_dotenv
from pymongo import MongoClient

TEST_DB_NAME = "specfuzz_test_db"


class ControlledHTTPServer(HTTPServer):
    """HTTPServer subclass with typed attributes for test routing and request logging."""

    def __init__(
        self,
        server_address: tuple[str, int],
        RequestHandlerClass: type[BaseHTTPRequestHandler],
    ) -> None:
        super().__init__(server_address, RequestHandlerClass)
        self.base_url: str = f"http://127.0.0.1:{self.server_port}"
        self.route_table: dict[tuple[str, str], tuple[int, Any]] = {}
        self.received_requests: list[dict[str, Any]] = []


class ControlledTestHandler(BaseHTTPRequestHandler):
    """HTTP handler that logs requests and serves responses from server.route_table."""
    def do_GET(self):
        self._handle_request("GET")

    def do_POST(self):
        self._handle_request("POST")

    def _handle_request(self, method: str):
        assert isinstance(self.server, ControlledHTTPServer)
        path = urlparse(self.path).path

        content_length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(content_length) if content_length > 0 else b""
        try:
            parsed_body = json.loads(raw_body.decode("utf-8")) if raw_body else None
        except json.JSONDecodeError:
            parsed_body = raw_body.decode("utf-8", errors="replace")

        self.server.received_requests.append(
            {
                "method": method,
                "path": path,
                "headers": dict(self.headers),
                "body": parsed_body,
            }
        )

        status_code, response_body = self.server.route_table.get(
            (method, path),
            (404, {"error": f"Route {method} {path} not configured"}),
        )

        payload_bytes = json.dumps(response_body).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload_bytes)))
        self.end_headers()
        self.wfile.write(payload_bytes)

    def log_message(self, format, *args):
        # Silences default stderr HTTP logs so pytest output stays clean
        return


@pytest.fixture(scope="session")
def _session_http_server():
    server = ControlledHTTPServer(("127.0.0.1", 0), ControlledTestHandler)
    server.base_url = f"http://127.0.0.1:{server.server_port}"
    server.route_table = {}
    server.received_requests = []

    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    yield server

    server.shutdown()
    server.server_close()


@pytest.fixture(scope="function")
def local_server(_session_http_server):
    """Provides a clean, isolated local HTTP server for each system test."""
    _session_http_server.received_requests.clear()

    _session_http_server.route_table = {
        ("GET", "/items"): (200, {"status": "ok"}),
        ("GET", "/users/1"): (200, {"user_id": "not_an_integer"}),
        ("GET", "/broken"): (502, {"error": "Bad Gateway"}),
        ("GET", "/healthy"): (200, {"status": "healthy"}),
        ("POST", "/users"): (400, {"error": "Bad Request"}),
        ("POST", "/orders"): (500, {"error": "db crash"}),
        ("POST", "/products"): (201, {"created": True}),
    }

    return _session_http_server


@pytest.fixture(scope="session", autouse=True)
def _mongo_client():
    """Entry-criteria gate: fail fast if Docker MongoDB is not reachable."""
    load_dotenv()
    mongo_url = os.getenv("MONGODB_DATABASE_URL", "mongodb://localhost:27017")
    client = MongoClient(mongo_url, serverSelectionTimeoutMS=2000)

    try:
        client.admin.command("ping")
    except Exception as exc:
        pytest.fail(
            f"Entry criteria not met: MongoDB is not reachable at {mongo_url}. "
            f"Start your Docker container first. ({exc})"
        )

    yield client
    client.close()


@pytest.fixture(scope="function", autouse=True)
def isolated_env(tmp_path, monkeypatch, _mongo_client):
    """Isolates file storage, working directory, and MongoDB per test."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FILE_STORAGE_BASE_DIRECTORY", str(tmp_path))
    monkeypatch.setenv("MONGODB_DATABASE_NAME", TEST_DB_NAME)

    _mongo_client.drop_database(TEST_DB_NAME)
    yield _mongo_client[TEST_DB_NAME]
    _mongo_client.drop_database(TEST_DB_NAME)
