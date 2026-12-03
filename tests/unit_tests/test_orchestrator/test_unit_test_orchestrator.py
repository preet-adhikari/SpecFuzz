from unittest.mock import MagicMock

from test_orchestrator.test_orchestrator import TestOrchestrator


class TestUnitTestOrchestrator:
    def test_orchestrator_initializes_with_injected_storage(self):
        # Arrange
        mock_storage = MagicMock()
        mock_security_injector = MagicMock()  

        sample_list = []
        sample_int = 0

        # Act
        orchestrator = TestOrchestrator(
            test_suite=sample_list,
            seed=sample_int,
            storage_strategy=mock_storage,
            security_injector=mock_security_injector,
        )

        # Assert
        assert orchestrator._storage == mock_storage
        assert orchestrator.security_injector == mock_security_injector
