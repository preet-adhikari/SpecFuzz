import json
import os

from execution_engine.execution_result import ExecutionResult
from test_results_storage.file_storage_strategy import FileStorageStrategy
from validation_engine.validation_result import ValidationResult


class TestIntegrationFileStorageStrategy:
    def test_file_storage_strategy_should_save_test_results_to_disk(self, tmp_path):
        """Integration test between FileStorageStrategy and File System"""
        # Arrange

        fake_validation_result = ValidationResult(
            validation_result_status=True,
            job={"test_case": "happy_path"},
            execution_result=ExecutionResult(
                is_success=True, response_time=0.1, status_code=200
            ),
            validation_context=[],
        )

        sut = FileStorageStrategy(tmp_path)
        test_run_metadata = {
            "test_run_id": "run_999",
            "target": "bifrost_api",
            "seed": 1234565,
        }
        expected_file_path = tmp_path / "run_run_999.jsonl"

        # Act
        sut.initialize_storage(test_run_metadata)
        save_status = sut.save(fake_validation_result)
        # Read file to see data was written
        with open(expected_file_path, "r") as f:
            lines = f.readlines()

        # Assert
        assert save_status is True
        assert os.path.exists(expected_file_path)

        assert len(lines) == 2
        saved_metadata = json.loads(lines[0])
        assert saved_metadata["test_run_id"] == "run_999"

        saved_result = json.loads(lines[1])
        assert saved_result["validation_result_status"] is True


    def test_file_storage_creates_unique_file_per_run(self, tmp_path):
        # Arrange
        sut_1 = FileStorageStrategy(base_directory=str(tmp_path))
        sut_2 = FileStorageStrategy(base_directory=str(tmp_path))

        metadata_1 = {"test_run_id": "run_001", "target": "bifrost_api"}
        metadata_2 = {"test_run_id": "run_002", "target": "bifrost_api"}

        fake_result = ValidationResult(
            validation_result_status=True,
            job={"test_case": "happy_path"},
            execution_result=ExecutionResult(
                is_success=True, response_time=0.1, status_code=200
            ),
            validation_context=[],
        )

        # Act
        sut_1.initialize_storage(metadata_1)
        is_saved_1 = sut_1.save(fake_result)

        sut_2.initialize_storage(metadata_2)
        is_saved_2 = sut_2.save(fake_result)

        # Assert
        assert is_saved_1 is True
        assert is_saved_2 is True

        expected_file_1 = tmp_path / "run_run_001.jsonl"
        expected_file_2 = tmp_path / "run_run_002.jsonl"

        assert expected_file_1.exists()
        assert expected_file_2.exists()
        assert len(list(tmp_path.glob("*.jsonl"))) == 2

        lines_1 = expected_file_1.read_text(encoding="utf-8").splitlines()
        lines_2 = expected_file_2.read_text(encoding="utf-8").splitlines()

        assert json.loads(lines_1[0])["test_run_id"] == "run_001"
        assert json.loads(lines_2[0])["test_run_id"] == "run_002"
