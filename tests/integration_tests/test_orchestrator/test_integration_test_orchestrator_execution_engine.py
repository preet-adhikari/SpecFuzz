from unittest.mock import MagicMock, patch

from test_orchestrator.security_injector import SecurityInjector
from test_orchestrator.test_orchestrator import TestOrchestrator
from test_results_storage.base import BaseStorageStrategy


class TestIntegrationTestOrchestratorExecutionEngine:

    @patch("execution_engine.execution_engine.requests.Session.request")
    def test_integration_orchestrator_executes_and_hands_off_to_execution_engine_on_valid_response(
        self, mock_request, tmp_path, monkeypatch
    ):
        # Arrange
        monkeypatch.chdir(tmp_path)  # Keep test_results.jsonl inside tmp_path

        expected_url = "https://api.example.com/items"
        expected_payload = {"name": "widget", "quantity": 5}

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.text = '{"status": "ok"}'
        mock_response.json.return_value = {"status": "ok"}
        mock_response.url = expected_url
        mock_response.iter_content.return_value = [b'{"status": "ok"}']           
        mock_request.return_value.__enter__.return_value = mock_response

        mock_storage = MagicMock(spec=BaseStorageStrategy)
        security_injector = SecurityInjector()
        test_suite = [
            {
                "endpoint": expected_url,
                "method": "POST",
                "payload": expected_payload,
                "expected_response": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"status": {"type": "string"}},
                                }
                            }
                        },
                    }
                },
                "security": [],
            }
        ]

        sut = TestOrchestrator(
            test_suite=test_suite,
            seed=42,
            storage_strategy=mock_storage,
            security_injector=security_injector,
        )
        assert len(sut.pending_queue) == 1
        assert sut.pending_queue[0]["status"] == "pending"

        # Act
        sut.execute_tests()

        # Assert
        assert len(sut.pending_queue) == 0
        assert len(sut.completed_jobs) == 1
        assert len(sut.dead_jobs) == 0
        assert sut.completed_jobs[0]["status"] == "completed"

        mock_request.assert_called_once()
        _, kwargs = mock_request.call_args
        assert kwargs["method"] == "POST"
        assert kwargs["url"] == expected_url
        assert kwargs["json"] == expected_payload
        assert kwargs["headers"]["Content-Type"] == "application/json"
        assert kwargs["headers"]["Accept"] == "application/json"

        mock_storage.save.assert_called_once()

    @patch("execution_engine.execution_engine.requests.Session.request")
    def test_integration_orchestrator_retries_and_marks_job_dead_on_503_response(self, mock_request, tmp_path, monkeypatch):
        # Arrange
        monkeypatch.chdir(tmp_path)

        mock_response = MagicMock()
        mock_response.ok = False
        mock_response.status_code = 503
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.url = "https://api.example.com/health"
        mock_response.iter_content.return_value = [b'{"error": "Service Unavailable"}']
        mock_request.return_value.__enter__.return_value = mock_response

        mock_storage = MagicMock(spec=BaseStorageStrategy)
        security_injector = SecurityInjector()

        test_suite = [
            {
                "endpoint": "https://api.example.com/health",
                "method": "GET",
                "payload": None,
                "expected_response": {"200": {"description": "OK"}},
                "security": [],
            }
        ]

        sut = TestOrchestrator(
            test_suite=test_suite,
            seed=42,
            storage_strategy=mock_storage,
            security_injector=security_injector,
        )

        # Act
        sut.execute_tests()

        # Assert
        assert len(sut.dead_jobs) == 1
        assert sut.dead_jobs[0]["status"] == "dead"
        assert mock_request.call_count == 3
