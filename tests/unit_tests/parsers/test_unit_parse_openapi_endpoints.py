from parsers.parse_openapi_endpoints import parse_openapi_endpoints
from parsers.parsed_endpoint_data import ParsedDataPackage, ServerData


class TestUnitParseAPIEndpoints:
    def test_unit_parse_api_endpoints_parses_valid_methods_and_skips_non_http_keys(
        self,
    ):
        # Arrange
        processed_spec = {
            "servers": [{"url": "https://api.example.com"}],
            "paths": {
                "/users": {
                    "summary": "User operations",  # Should be ignored
                    "get": {
                        "responses": {"200": {"description": "OK"}},
                        "parameters": [{"name": "limit", "in": "query"}],
                    },
                    "post": {
                        "requestBody": {"required": True},
                        "responses": {"201": {"description": "Created"}},
                    },
                }
            },
        }

        # Act
        sut = parse_openapi_endpoints(processed_spec)

        # Assert
        assert isinstance(sut, ParsedDataPackage)
        assert len(sut.operations) == 2

        assert sut.operations[0].path == "/users"
        assert sut.operations[0].method == "GET"

        assert sut.operations[1].path == "/users"
        assert sut.operations[1].method == "POST"

    def test_unit_parse_api_endpoints_operation_level_server_overrides_global_server(
        self,
    ):
        # Arrange
        processed_spec = {
            "servers": [{"url": "https://global.example.com"}],
            "paths": {
                "/payments": {
                    "post": {
                        "servers": [{"url": "https://payments.example.com"}],
                        "responses": {"200": {"description": "OK"}},
                    }
                }
            },
        }

        # Act
        # TODO: Call parse_openapi_endpoints(processed_spec)
        sut = parse_openapi_endpoints(processed_spec)

        # Assert
        server = sut.operations[0].servers
        assert isinstance(server, ServerData)
        assert server.url == "https://payments.example.com"

    def test_empty_operation_security_overrides_global_security(self):
        # Arrange
        processed_spec = {
            "servers": [{"url": "https://api.example.com"}],
            "security": [{"BearerAuth": []}],
            "paths": {
                "/health": {
                    "get": {
                        "security": [],  # Explicitly public endpoint
                        "responses": {"200": {"description": "Healthy"}},
                    }
                }
            },
        }

        # Act
        sut = parse_openapi_endpoints(processed_spec)
        # TODO: Call parse_openapi_endpoints(processed_spec)

        # Assert
        assert sut.operations[0].security == []
        # TODO: Assert result.operations[0].security == []
