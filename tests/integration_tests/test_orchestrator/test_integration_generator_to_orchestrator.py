from unittest.mock import MagicMock

from parsers.parsed_endpoint_data import ParsedDataPackage, PathEndpointData, ServerData
from test_generator.fuzzing_strategy import HappyPathStrategy
from test_generator.test_generator import TestGenerator
from test_orchestrator.security_injector import SecurityInjector
from test_orchestrator.test_orchestrator import TestOrchestrator
from test_results_storage.base import BaseStorageStrategy


class TestIntegrationGeneratorToOrchestrator:
    def test_integration_test_generator_hands_off_full_batch_to_orchestrator_pending_queue(
        self,
    ):
        # Arrange
        server = ServerData(url="https://api.example.com", description="Test Server")
        parsed_data = ParsedDataPackage(
            operations=[
                PathEndpointData(
                    path="/items",
                    method="GET",
                    servers=[server],
                    parameters=[],
                    request_body=None,
                    response={"200": {"description": "OK"}},
                    security=[],
                ),
                PathEndpointData(
                    path="/items",
                    method="POST",
                    servers=[server],
                    parameters=[],
                    request_body={
                        "content": {
                            "application/json": {
                                "schema": {
                                    "type": "object",
                                    "properties": {"name": {"type": "string"}},
                                }
                            }
                        }
                    },
                    response={"201": {"description": "Created"}},
                    security=[],
                ),
            ]
        )

        generator = TestGenerator(strategy=HappyPathStrategy(), seed=42)
        mock_storage = MagicMock(spec=BaseStorageStrategy)
        security_injector = SecurityInjector()

        # Act
        test_suite = generator.generate_test_cases(parsed_data)
        sut = TestOrchestrator(
            test_suite=test_suite,
            seed=42,
            storage_strategy=mock_storage,
            security_injector=security_injector,
        )

        # Assert
        assert len(test_suite) > 0
        assert len(sut.pending_queue) == len(test_suite)

        for test_case, job in zip(test_suite, sut.pending_queue):
            assert job["status"] == "pending"
            assert job["tries"] == 0
            assert job["test_case"] == test_case
