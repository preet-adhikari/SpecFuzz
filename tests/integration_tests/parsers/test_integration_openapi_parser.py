import yaml

from parsers.openapi_parser import OpenAPIParser
from parsers.parsed_endpoint_data import ParsedDataPackage


class TestIntegrationOpenAPIParser:
    def test_integration_full_openapi_parser_pipeline_resolves_refs_and_returns_operations(
        self, tmp_path
    ):
        #Arrange
        spec_dict = {
            "openapi": "3.0.3",
            "info": {"title": "Integration Test API", "version": "1.0.0"},
            "servers": [{"url": "https://api.integration-test.com"}],
            "paths": {
                "/items": {
                    "post": {
                        "requestBody": {
                            "required": True,
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Item"}
                                }
                            },
                        },
                        "responses": {"201": {"description": "Created"}},
                    }
                }
            },
            "components": {
                "schemas": {
                    "Item": {
                        "type": "object",
                        "properties": {"name": {"type": "string"}},
                    }
                }
            },
        }
        spec_file = tmp_path / "integration_spec.yaml"
        spec_file.write_text(yaml.safe_dump(spec_dict))

        # Act
        sut = OpenAPIParser(str(spec_file))
        result = sut.parse()

        # Assert
        assert isinstance(result, ParsedDataPackage)
        assert len(result.operations) == 1

        operation = result.operations[0]
        assert operation.path == "/items"
        assert operation.method == "POST"

        
        assert operation.request_body is not None
        schema = operation.request_body["content"]["application/json"][
            "schema"
        ]
        assert "$ref" not in schema
        assert schema["type"] == "object"


