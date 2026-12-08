from unittest.mock import Mock

import pytest

from execution_engine.execution_result import ExecutionResult
from validation_engine.api_spec_validator_strategy.openapiv3xx_validator_strategy import (
    OpenAPIV3xxValidatorStrategy,
)
from validation_engine.validation_engine import ValidationEngine


class TestUnitValidationEngine:

    def test_validation_engine_should_pass_valid_json_payload(self):

        job = {
            "test_case": {
                "expected_response": {
                    "200": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["user_id", "status"],
                                    "properties": {
                                        "user_id": {"type": "integer"},
                                        "status": {"type": "string"},
                                    },
                                }
                            }
                        }
                    }
                }
            }
        }

        fake_api_response = ExecutionResult(
            is_success=True,
            response_time=0.145,
            status_code=200,
            response_header={"content-type": "application/json"},
            response_body=b'{"user_id": 1211, "status": "active"}',
        )
        sut = ValidationEngine()

        # Act
        result = sut.validate(job, fake_api_response)

        assert result.validation_result_status is True
        assert len(result.validation_context) == 0

        assert result.job == job
        assert result.execution_result == fake_api_response

    def test_validation_engine_should_fail_payload_that_doesnt_match_expected_response(
        self,
    ):
        # Arrange
        job = {
            "test_case": {
                "expected_response": {
                    "200": {
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["user_id", "status"],
                                    "properties": {
                                        "user_id": {"type": "integer"},
                                        "status": {"type": "string"},
                                    },
                                }
                            }
                        }
                    }
                }
            }
        }

        fake_api_response = ExecutionResult(
            is_success=True, response_time=0.224, status_code=404
        )

        sut = ValidationEngine()

        # Act
        result = sut.validate(job, fake_api_response)

        # Assert
        assert result.validation_result_status is False
        assert len(result.validation_context) == 1

        assert result.validation_context[0].get("rule") == "status_code_mismatch"

    @pytest.mark.parametrize(
        "raw_content_type",
        [
            "application/json;charset=UTF-8",
            "application/json; charset=utf-8",
            "Application/JSON; charset=UTF-8",
        ],
    )
    def test_unit_validation_engine_accepts_content_type_with_charset_and_case_variations(
        self, raw_content_type,
    ):
        # Arrange
        engine = ValidationEngine()

        job = {
            "test_case": {
                "expected_response": {
                    "200": {
                        "description": "OK",
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "required": ["status"],
                                    "properties": {"status": {"type": "string"}},
                                }
                            }
                        },
                    }
                }
            }
        }

        execution_result = Mock(spec=ExecutionResult)
        execution_result.error_message = None
        execution_result.status_code = 200
        execution_result.response_header = {"Content-Type": raw_content_type}
        execution_result.response_body = b'{"status": "ok"}'

        # Act
        result = engine.validate(job, execution_result)

        # Assert
        assert result.validation_result_status is True
        assert result.validation_context == []
