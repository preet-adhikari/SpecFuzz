import pytest

from test_orchestrator.security_injector import SecurityInjector


class TestUnitSecurityInjector:
    @pytest.fixture
    def mock_env(self, monkeypatch: pytest.MonkeyPatch):
        """Mocks env variables just for these tests"""
        monkeypatch.setenv("BASIC_AUTH", "Basic testuser:testpass")
        monkeypatch.setenv("API_KEY", "test_api_key_123")
        monkeypatch.setenv("BEARER_TOKEN", "Bearer static_jwt_123")
        monkeypatch.setenv("OAUTH_TOKEN", "Bearer oauth_access_token_456")

    def test_unit_process_headers_returns_populated_dict_for_happy_path(self, mock_env):
        # Arrange
        sut = SecurityInjector()
        instructions = [
            {"key_name": "X-API-Key", "inject_token": "<INJECT_APIKEYAUTH_HERE>"},
            {"key_name": "Authorization", "inject_token": "<INJECT_BEARER_HERE>"},
            {"key_name": "Authorization", "inject_token": "<INJECT_OAUTH2_HERE>"},
        ]

        # Act
        result = sut.process_headers(instructions)

        # Assert
        assert result == {
            "X-API-Key": "test_api_key_123",
            "Authorization": "Bearer static_jwt_123_no_prefix",
            "Authorization": "Bearer oauth_access_token_456",
        }

    def test_unit_process_headers_returns_empty_for_unauthenticated_request_test(
        self, mock_env
    ):
        # Arrange
        sut = SecurityInjector()
        instructions = [
            {"key_name": "Authorization", "inject_token": "<INJECT_MISSING>"}
        ]
        # Act
        result = sut.process_headers(instructions)

        # Assert
        assert result == {}

    def test_unit_process_headers_returns_malformed_garbage_for_mutated_garbage_test(
        self, mock_env
    ):
        # Arrange
        sut = SecurityInjector()
        instructions = [
            {"key_name": "Authorization", "inject_token": "<INJECT_GARBAGE>"}
        ]
        # Act
        result = sut.process_headers(instructions)
        # Assert
        assert result == {"Authorization": "Malformed !@#GARBAGE_TOKEN#@! 12345"}
