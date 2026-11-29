import pytest

from load_spec_file import load_spec_file

class TestUnitLoadSpecFile:
    def test_unit_load_spec_file_rejects_malformed_json(self, tmp_path):
        # Arrange
        bad_json_file = tmp_path / "broken.json"
        bad_json_file.write_text('{"openapi": "3.0.0", "paths": {')

        # Act & Assert
        with pytest.raises(ValueError, match="Invalid JSON format: "):
            load_spec_file(str(bad_json_file))

    def test_unit_load_spec_file_rejects_malformed_yaml(self, tmp_path):
        # Arrange
        bad_yaml_file = tmp_path / "broken.yaml"
        bad_yaml_file.write_text("openapi: 3.0.0\npaths: [unclosed_bracket")

        # Act & Assert
        with pytest.raises(ValueError, match="Invalid YAML format: "):
            load_spec_file(str(bad_yaml_file))


    def test_unit_load_spec_file_rejects_unsupported_file_extension(self, tmp_path):
        # Arrange
        txt_file = tmp_path / "spec.txt"
        txt_file.write_text("just plain text")

        # Act & Assert
        with pytest.raises(ValueError, match="Unsupported file extension. Please use .yaml, .yml or .json file."):
            load_spec_file(str(txt_file))
