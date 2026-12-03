from unittest.mock import MagicMock, patch

from execution_engine.execution_engine import ExecutionEngine
from execution_engine.execution_engine_request_data import ExecutionEngineRequestData
from validation_engine.validation_engine import ValidationEngine


class TestIntegrationExecutionToValidationEngine:

    @patch("execution_engine.execution_engine.requests.Session.request")
    def test_integration_execution_to_validation_passes_on_matching_schema(
        self, mock_request
    ):
        # Arrange
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.url = "https://api.example.com/items"
        mock_response.iter_content.return_value = [b'{"name": "widget"}']
        mock_request.return_value.__enter__.return_value = mock_response

        request_data = ExecutionEngineRequestData(
            method="GET",
            url="https://api.example.com/items",
            headers={"Accept": "application/json"},
            payload=None,
        )
        job = {
            "test_case": {
                "endpoint": "https://api.example.com/items",
                "method": "GET",
                "expected_response": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {"name": {"type": "string"}},
                                }
                            }
                        },
                    }
                },
            }
        }

        execution_engine = ExecutionEngine()
        validation_engine = ValidationEngine()

        # Act
        exec_result = execution_engine.automate_http_request(request_data)
        validation_result = validation_engine.validate(job= job, execution_engine_result=exec_result)

        # Assert
        assert validation_result.validation_result_status is True
        assert validation_result.execution_result == exec_result

    @patch("execution_engine.execution_engine.requests.Session.request")
    def test_integration_execution_to_validation_fails_on_schema_mismatch(
        self, mock_request
    ):
        # Arrange
        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.url = "https://api.example.com/items"
        # Wrong type: "name" is an integer instead of a string
        mock_response.iter_content.return_value = [b'{"name": 12345}']
        mock_request.return_value.__enter__.return_value = mock_response

        request_data = ExecutionEngineRequestData(
            method="GET",
            url="https://api.example.com/items",
            headers={"Accept": "application/json"},
            payload=None,
        )
        job = {
            "test_case": {
                "endpoint": "https://api.example.com/items",
                "method": "GET",
                "expected_response": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["name"],
                                    "properties": {"name": {"type": "string"}},
                                }
                            }
                        },
                    }
                },
            }
        }

        execution_engine = ExecutionEngine()
        validation_engine = ValidationEngine()

        # Act
        exec_result = execution_engine.automate_http_request(request_data)
        validation_result = validation_engine.validate(job= job, execution_engine_result=exec_result)

        #Assert
        assert validation_result.validation_result_status is False
        assert validation_result.execution_result == exec_result
        
