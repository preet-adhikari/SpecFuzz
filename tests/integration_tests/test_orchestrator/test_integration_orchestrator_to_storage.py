import json
from unittest.mock import MagicMock, patch

from shared.dto_contracts import TestRunResults
from test_orchestrator.security_injector import SecurityInjector
from test_orchestrator.test_orchestrator import TestOrchestrator
from test_results_storage.composite_storage_strategy.base import CompositeStorageStrategy
from test_results_storage.file_storage_strategy import FileStorageStrategy
from test_results_storage.mongodb_storage_strategy import MongoDBStorageStrategy


class TestIntegrationOrchestratorToStorage:

    @patch("test_results_storage.mongodb_storage_strategy.MongoClient")
    @patch("execution_engine.execution_engine.requests.Session.request")
    def test_integration_orchestrator_persists_results_to_jsonl_and_mongodb(
        self, mock_request, mock_mongo_client, tmp_path, monkeypatch
    ):
        # Arrange
        monkeypatch.chdir(tmp_path)  

        expected_url = "https://api.example.com/items"
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.url = expected_url
        mock_response.iter_content.return_value = [b'{"status": "ok"}']
        mock_request.return_value.__enter__.return_value = mock_response

        stored_metadata = []
        stored_results = []

        mock_metadata_col = MagicMock()
        mock_metadata_col.insert_one.side_effect = lambda doc: stored_metadata.append(
            doc
        )
        mock_metadata_col.find_one.side_effect = lambda q: next(
            (m for m in stored_metadata if m["test_run_id"] == q["test_run_id"]), None
        )

        mock_results_col = MagicMock()
        mock_results_col.insert_one.side_effect = lambda doc: stored_results.append(doc)
        mock_results_col.find.side_effect = lambda q: [
            r for r in stored_results if r["test_run_id"] == q["test_run_id"]
        ]

        mock_db = {
            "test_runs": mock_metadata_col,
            "validation_results": mock_results_col,
        }
        mock_mongo_client.return_value.__getitem__.return_value = mock_db

        mongo_storage = MongoDBStorageStrategy(
            connection_url="mongodb://localhost:27017"
        )
        file_storage = FileStorageStrategy(
            base_directory=str(tmp_path / "specfuzz_runs")
        )
        composite_storage = CompositeStorageStrategy(
            strategies=[mongo_storage, file_storage]
        )

        test_suite = [
            {
                "endpoint": expected_url,
                "method": "GET",
                "payload": None,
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
            storage_strategy=composite_storage,
            security_injector=SecurityInjector(),
        )

        # Act
        final_results = sut.execute_tests()

        # Assert
        assert file_storage.file_path is not None
        with open(file_storage.file_path, "r") as f:
            lines = f.readlines()

        assert len(lines) == 2
        metadata = json.loads(lines[0])
        saved_jsonl = json.loads(lines[1])

        assert metadata["random_seed"] == 42
        assert saved_jsonl["validation_result_status"] is True
        assert saved_jsonl["job"]["test_case"]["endpoint"] == expected_url

        assert len(stored_metadata) == 1
        assert len(stored_results) == 1
        assert stored_results[0]["validation_result_status"] is True
        assert stored_results[0]["test_run_id"] == stored_metadata[0]["test_run_id"]

        assert isinstance(final_results, TestRunResults)
        assert final_results.total_endpoints == 1
        assert final_results.passed_percentage == 100.0
