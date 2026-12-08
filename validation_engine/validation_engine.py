import json
import pprint
import sys

from execution_engine.execution_result import ExecutionResult

from validation_engine.media_type_parser_strategy.json_media_type_parser_strategy import (
    JSONMediaTypeParserStrategy,
)
from validation_engine.validation_result import ValidationResult
from validation_engine.validator_factory.base import ValidatorFactory


class ValidationEngine:
    def __init__(self):
        self._factory = ValidatorFactory()

    # def __init__(self, test_case: dict, execution_engine_result : ExecutionResult) -> None:
    #     self._test_case = test_case
    #     self._execution_engine_result = execution_engine_result

    @staticmethod
    def _normalize_content_type(content_type: str | None) -> str:
        if not content_type:
            return ""
        return content_type.split(";", 1)[0].strip().lower()

    def validate(
        self, job: dict, execution_engine_result: ExecutionResult
    ) -> ValidationResult:
        """Validates data by comparing the expected response with the executed response"""

        if execution_engine_result.error_message:
            return ValidationResult(
                validation_result_status=False,
                job=job,
                execution_result=execution_engine_result,
                validation_context=[
                    {
                        "field": "execution",
                        "rule": "execution_error",
                        "message": execution_engine_result.error_message,
                    }
                ],
            )

        expected_response_body = job.get("test_case", {}).get("expected_response") or {}
        for status_code in expected_response_body:
            if status_code == str(execution_engine_result.status_code):

                if (expected_response_body.get(status_code) == {}) or (
                    expected_response_body.get(status_code, {}).get("content", {}) == {}
                ):
                    return ValidationResult(
                        validation_result_status=True,
                        job=job,
                        execution_result=execution_engine_result,
                        validation_context=[
                            {
                                "message": "Status code matched, no response body expected."
                            }
                        ],
                    )
                else:
                    # Compare content-type of the response
                    expected_content_types = expected_response_body.get(
                        status_code, {}
                    ).get("content", {})
                    actual_content_type = None
                    if execution_engine_result.response_header:
                        headers_lower = {
                            k.lower(): v
                            for k, v in execution_engine_result.response_header.items()
                        }
                        actual_content_type = headers_lower.get("content-type")

                    normalized_actual = self._normalize_content_type(
                        actual_content_type
                    )

                    for expected_content_type in expected_content_types:
                        normalized_expected = self._normalize_content_type(
                            expected_content_type
                        )

                        if normalized_expected == normalized_actual:
                            # TODO: Add more content types
                            if normalized_expected == "application/json":
                                if execution_engine_result.response_body:
                                    try:
                                        parser_strategy = JSONMediaTypeParserStrategy()
                                        actual_response_json = parser_strategy.parse(
                                            execution_engine_result.response_body
                                        )
                                        expected_response_json = (
                                            expected_content_types.get(
                                                expected_content_type
                                            )
                                        )
                                        spec_validator = self._factory.get_validator(
                                            "openapi_v3xx"
                                        )

                                        validation_result_status, validation_context = (
                                            spec_validator.validate(
                                                expected_response=expected_response_json,
                                                actual_response=actual_response_json,
                                            )
                                        )

                                        return ValidationResult(
                                            validation_result_status,
                                            job,
                                            execution_engine_result,
                                            validation_context,
                                        )

                                    except json.JSONDecodeError:
                                        return ValidationResult(
                                            validation_result_status=False,
                                            job=job,
                                            execution_result=execution_engine_result,
                                            validation_context=[
                                                {
                                                    "field": "root",
                                                    "rule": "parse_error",
                                                    "message": "Failed to parse JSON: Response body is corrupted or invalid.",
                                                }
                                            ],
                                        )
                                # Empty body
                                return ValidationResult(
                                    validation_result_status=False,
                                    job=job,
                                    execution_result=execution_engine_result,
                                    validation_context=[
                                        {
                                            "field": "body",
                                            "rule": "missing_body",
                                            "message": "Expected JSON body, but the response body was empty.",
                                        }
                                    ],
                                )

                    # Content didn't match
                    return ValidationResult(
                        validation_result_status=False,
                        job=job,
                        execution_result=execution_engine_result,
                        validation_context=[
                            {
                                "field": "header.content-type",
                                "rule": "content_type_mismatch",
                                "message": f"Content-Type mismatch: Expected {list(expected_content_types.keys())}, got '{actual_content_type}'",
                            }
                        ],
                    )

        # API returned status code that wasn't in the expected status codes.
        return ValidationResult(
            validation_result_status=False,
            job=job,
            execution_result=execution_engine_result,
            validation_context=[
                {
                    "field": "header.status_code",
                    "rule": "status_code_mismatch",
                    "message": f"Unexpected status code {execution_engine_result.status_code}. Expected one of: {list(expected_response_body.keys())}",
                }
            ],
        )
