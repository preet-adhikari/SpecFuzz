import pytest

from parsers.resolve_ref_openapi_spec import find_and_resolve_refs


class TestUnitResolveRefOpenAPISpec:
    def test_resolves_internal_ref_in_place(self):
        # Arrange
        spec = {
            "openapi": "3.0.0",
            "paths": {
                "/users": {
                    "get": {
                        "responses": {
                            "200": {
                                "content": {
                                    "application/json": {
                                        "schema": {"$ref": "#/components/schemas/User"}
                                    }
                                }
                            }
                        }
                    }
                }
            },
            "components": {
                "schemas": {
                    "User": {
                        "type": "object",
                        "properties": {
                            "id": {"type": "integer"},
                            "name": {"type": "string"},
                        },
                    }
                }
            },
        }

        # Act
        find_and_resolve_refs(spec, spec, "dummy_spec.yaml")

        # Assert
        resolved_schema = spec["paths"]["/users"]["get"]["responses"]["200"]["content"][
            "application/json"
        ]["schema"]

        assert "$ref" not in resolved_schema
        assert resolved_schema["type"] == "object"
        assert "id" in resolved_schema["properties"]
        assert "name" in resolved_schema["properties"]

    def test_exits_with_code_1_on_broken_internal_ref(self):
        # Arrange
        spec = {
            "openapi": "3.0.0",
            "paths": {
                "/users": {
                    "get": {"schema": {"$ref": "#/components/schemas/DoesNotExist"}}
                }
            },
            "components": {"schemas": {}},
        }

        # Act & Assert
        with pytest.raises(SystemExit) as exc_info:
            find_and_resolve_refs(spec, spec, "dummy_spec.yaml")

        assert exc_info.value.code == 1
