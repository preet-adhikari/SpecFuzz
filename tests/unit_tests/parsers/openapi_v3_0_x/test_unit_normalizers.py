from parsers.openapi_v3_0_x.normalizers import handle_security, handle_servers, normalize_schema


class TestUnitNormalizers:
    def test_unit_normalize_schema_flattens_all_of(self):
        # Arrange
        spec_with_all_of = {
            "allOf": [
                {
                    "type": "object",
                    "required": ["id"],
                    "properties": {"id": {"type": "integer"}},
                },
                {
                    "type": "object",
                    "required": ["name"],
                    "properties": {"name": {"type": "string"}},
                },
            ]
        }

        # Act
        sut = normalize_schema(spec_with_all_of)

        # Assert
        assert "allOf" not in sut
        assert sut["type"] == "object"
        assert "id" in sut["properties"]
        assert "name" in sut["properties"]
        assert sut["required"] == ["id", "name"]

    def test_unit_handle_servers_substitutes_variables_and_skips_malformed_url(self):
        # Arrange
        spec_servers = {
            "servers": [
                {
                    "url": "https://{env}.example.com/api",
                    "description": "Templated server",
                    "variables": {"env": {"default": "staging"}},
                },
                {"url": "/api/v1", "description": "Relative server"},
                {"url": "//malformed.example.com"},  # Should be skipped
                {"url": "missing-protocol.com/api"},  # Should be skipped
            ]
        }

        # Act
        sut = handle_servers(spec_servers)

        # Assert
        assert len(sut) == 2
        assert sut[0].url == "https://staging.example.com/api"
        assert sut[1].url == "/api/v1"

    def test_unit_handle_security_resolves_single_and_compound_schemes(self):
        # Arrange
        spec_security = {
            "security": [
                {"BearerAuth": []},
                {"ApiKeyAuth": [], "OAuth2": ["read:users"]},
            ],
            "components": {
                "securitySchemes": {
                    "BearerAuth": {"type": "http", "scheme": "bearer"},
                    "ApiKeyAuth": {
                        "type": "apiKey",
                        "in": "header",
                        "name": "X-API-Key",
                    },
                    "OAuth2": {"type": "oauth2"},
                }
            },
        }

        # Act
        sut = handle_security(spec_security)

        # Assert
        assert sut is not None
        assert len(sut) == 2

        assert len(sut[0].schemes) == 1
        assert sut[0].schemes[0].scheme_name == "BearerAuth" 
        
        assert len(sut[1].schemes) == 2
        security_schemes = {s.scheme_name for s in sut[1].schemes}
        assert security_schemes == {"ApiKeyAuth", "OAuth2"}

