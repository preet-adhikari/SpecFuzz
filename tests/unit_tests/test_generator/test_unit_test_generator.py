import json
from unittest.mock import MagicMock

import pytest

from parsers.parsed_endpoint_data import ParsedDataPackage, PathEndpointData

from test_generator.fuzzing_strategy import HappyPathStrategy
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

    @pytest.fixture
    def dummy_package(self):
        """Creates a complex DTO package to stress-test the PRNG sequence."""
        dummy_operation = PathEndpointData(
            path="/characters",
            method="POST",
            request_body={
                "content": {
                    "application/json": {
                        "schema": {
                            "type": "object",
                            "required": ["name", "age", "is_god", "weapons"],
                            "properties": {
                                "name": {"type": "string"},
                                "age": {
                                    "type": "integer",
                                    "minimum": 50,
                                    "maximum": 1000,
                                },
                                "is_god": {"type": "boolean"},
                                "weapons": {
                                    "type": "array",
                                    "items": {"type": "string"},
                                },
                                "stats": {
                                    "type": "object",
                                    "properties": {
                                        "strength": {"type": "integer", "maximum": 10},
                                        "rage": {"type": "integer", "maximum": 10},
                                    },
                                },
                            },
                        }
                    }
                }
            },
            response={},
            security=[],
            servers=[],
            parameters=[],
        )
        return ParsedDataPackage(operations=[dummy_operation])

    # def test_generator_determinism_with_fixed_seed(self, dummy_package):
    #     seed_to_test = 12345

    #     generator_A = TestGenerator(strategy=HappyPathStrategy(), seed=seed_to_test)
    #     test_suite_A = generator_A.generate_test_cases(dummy_package)

    #     generator_B = TestGenerator(strategy=HappyPathStrategy(), seed=seed_to_test)
    #     test_suite_B = generator_B.generate_test_cases(dummy_package)

    #     # 2. ASSERT: The randomly generated strings/payloads MUST be perfectly identical
    #     assert (
    #         test_suite_A == test_suite_B
    #     ), "Determinism failed! The outputs diverged despite the same seed."

    # def test_generator_diverges_with_different_seeds(self, dummy_package):
    #     #Act
    #     generator_A = TestGenerator(strategy=HappyPathStrategy(), seed=11111)
    #     test_suite_A = generator_A.generate_test_cases(dummy_package)

    #     generator_B = TestGenerator(strategy=HappyPathStrategy(), seed=99999)
    #     test_suite_B = generator_B.generate_test_cases(dummy_package)

    #     #Assert
    #     assert (
    #         test_suite_A != test_suite_B
    #     ), "Generators produced identical output despite different seeds!"

    def test_generator_determinism_with_fixed_seed(self, dummy_package):
        seed_to_test = 12345

        generator_A = TestGenerator(strategy=HappyPathStrategy(), seed=seed_to_test)
        test_suite_A = generator_A.generate_test_cases(dummy_package)

        generator_B = TestGenerator(strategy=HappyPathStrategy(), seed=seed_to_test)
        test_suite_B = generator_B.generate_test_cases(dummy_package)

        # Extract just the payload from the first test case in each suite
        payload_A = test_suite_A[0].get("payload")
        payload_B = test_suite_B[0].get("payload")

        print("\n\n--- SAME SEED (12345) COMPARISON ---")
        print(f"Payload A:\n{json.dumps(payload_A, indent=2)}")
        print(f"Payload B:\n{json.dumps(payload_B, indent=2)}")
        print("------------------------------------\n")

        assert test_suite_A == test_suite_B

    def test_generator_diverges_with_different_seeds(self, dummy_package):
        generator_A = TestGenerator(strategy=HappyPathStrategy(), seed=11111)
        test_suite_A = generator_A.generate_test_cases(dummy_package)

        generator_B = TestGenerator(strategy=HappyPathStrategy(), seed=99999)
        test_suite_B = generator_B.generate_test_cases(dummy_package)

        payload_A = test_suite_A[0].get("payload")
        payload_B = test_suite_B[0].get("payload")

        print("\n\n--- DIFFERENT SEEDS (11111 vs 99999) COMPARISON ---")
        print(f"Payload A (Seed 11111):\n{json.dumps(payload_A, indent=2)}")
        print(f"Payload B (Seed 99999):\n{json.dumps(payload_B, indent=2)}")
        print("------------------------------------\n")

        assert test_suite_A != test_suite_B
