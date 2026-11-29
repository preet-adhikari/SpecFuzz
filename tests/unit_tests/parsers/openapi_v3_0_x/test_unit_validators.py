import pytest

from parsers.openapi_v3_0_x.validators import check_and_validate_specification_version


class TestUnitValidators:

    def test_unit_validators_accepts_valid_openapi_v3_spec(self):
        # Arrange
        valid_spec = {
            "openapi": "3.0.3",
            "info": {"title": "Test API", "version": "1.0.0"},
            "paths": {"/users": {}},
        }

        # Act
        sut = check_and_validate_specification_version(valid_spec)

        # Assert
        assert sut is True

    def test_unit_validators_rejects_unsupported_openapi_version(self):
        # Arrange
        old_spec = {
            "openapi": "2.0",
            "info": {"title": "Old API", "version": "1.0.0"},
            "paths": {"/users": {}},
        }

        # Act & Assert
        with pytest.raises(ValueError, match="Unsupported OpenAPI version: "):
            check_and_validate_specification_version(old_spec)

    def test_unit_validators_rejects_missing_openapi_key(self):
        # Arrange
        missing_key_spec = {
            "info": {"title": "No Version API", "version": "1.0.0"},
            "paths": {"/users": {}},
        }

        # Act & Assert
        with pytest.raises(ValueError, match="Invalid specification file. The openapi key is not present"):
            check_and_validate_specification_version(missing_key_spec)

    def test_unit_validators_rejects_missing_paths_object_in_the_spec(self):
        # Arrange
        missing_path_spec = {
            "openapi": "3.0.3",
            "info": {"title": "No Version API", "version": "1.0.0"},
        }

        # Act & Assert
        with pytest.raises(
            ValueError,
            match="Invalid Spec: Missing 'paths' object. There is nothing to test",
        ):
            check_and_validate_specification_version(missing_path_spec)

    def test_unit_validators_rejects_missing_info_in_spec(self):
        # Arrange
        missing_info_spec = {
            "openapi": "3.0.3",
            "paths": {"/users": {}}
        }

        # Act & Assert
        with pytest.raises(
            ValueError,
            match="Invalid Spec: Missing required 'info' object.",
        ):
            check_and_validate_specification_version(missing_info_spec)
