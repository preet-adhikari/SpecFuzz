from unittest.mock import MagicMock

import pytest

from test_generator.test_generator import TestGenerator


class TestUnitTestGenerator:
    @pytest.mark.parametrize(
        "scheme_type, scheme_name",
        [("http", "BasicAuth"), ("http", "BearerAuth"), ("apiKey", "ApiKeyAuth")],
    )
    def test_unit_test_generator_generates_negative_security_case_for_all_schemes(
        self, scheme_type, scheme_name
    ):
        # Arrange
        mock_strategy = MagicMock()
        mock_strategy.generate_path_params.return_value = {}
        mock_strategy.generate_payload.return_value = (
            {"name": "Kratos"},
            {"200": "OK"},
        )

        mock_operation = MagicMock()
        mock_operation.path = "/api/v1/sparta"
        mock_operation.method = "POST"
        mock_operation.request_body = {}
        mock_operation.response = {}
        mock_operation.servers = None

        # Inject the parameterized scheme dynamically
        mock_scheme = MagicMock()
        mock_scheme.scheme_name = scheme_name
        mock_scheme.mechanics = {"type": scheme_type, "in": "header"}
        mock_scheme.applied_scopes = []

        mock_security_req = MagicMock()
        mock_security_req.schemes = [mock_scheme]
        mock_operation.security = [mock_security_req]

        mock_parsed_data = MagicMock()
        mock_parsed_data.operations = [mock_operation]

        sut = TestGenerator(strategy=mock_strategy, seed=42)

        # Act
        test_suite = sut.generate_test_cases(mock_parsed_data)

        # Assert
        happy_tests = [
            t
            for t in test_suite
            if not any(
                sec.get("inject_token") in ["<INJECT_MISSING>", "<INJECT_GARBAGE>"]
                for sec in t.get("security", [])
            )
        ]

        missing_tests = [
            t
            for t in test_suite
            if any(
                sec.get("inject_token") == "<INJECT_MISSING>"
                for sec in t.get("security", [])
            )
        ]


        garbage_tests = [
            t
            for t in test_suite
            if any(
                sec.get("inject_token") == "<INJECT_GARBAGE>"
                for sec in t.get("security", [])
            )
        ]

        # The generator should create exactly the same amount of each
        assert len(happy_tests) == len(missing_tests) == len(garbage_tests)


        for ghost in missing_tests:
            assert ghost["security"][0]["inject_token"] == "<INJECT_MISSING>"

        for garbage in garbage_tests:
            assert garbage["security"][0]["inject_token"] == "<INJECT_GARBAGE>"
        pass
