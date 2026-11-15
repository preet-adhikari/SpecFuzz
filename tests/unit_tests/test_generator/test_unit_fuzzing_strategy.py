from test_generator.fuzzing_strategy import MissingRequiredFieldsStrategy, TypeMismatchStrategy


class TestUnitFuzzingStrategy:
    def test_unit_test_type_mismatch_corrupts_exactly_one_field_and_expects_422(self):
        # Arrange
        sut = TypeMismatchStrategy()
        dummy_schema = {
            "type": "object",
            "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
        }
        original_response = {"200": {"description": "OK"}}

        # Act
        payload, expected_response = sut.generate_payload(
            dummy_schema, original_response, "POST"
        )

        # Assert
        assert "422" in expected_response
        assert "200" not in expected_response

        corrupted_values = [
            val
            for val in payload.values()
            if isinstance(val, dict) and "corrupted_type" in val
        ]
        assert len(corrupted_values) == 1

        valid_values = [val for val in payload.values() if not isinstance(val, dict)]
        assert len(valid_values) == 1

    def test_unit_missing_required_fields_removes_field_and_expects_client_error(self):
        # Arrange
        sut = MissingRequiredFieldsStrategy()
        dummy_schema = {
            "type": "object",
            "required": ["username", "email"],
            "properties": {
                "username": {"type": "string"},
                "email": {"type": "string"},
                "bio": {"type": "string"},  
            },
        }
        original_response = {"201": {"description": "Created"}}

        # Act
        payload, expected_response = sut.generate_payload(
            dummy_schema, original_response, "POST"
        )

        # Assert 
        assert "422" in expected_response or "400" in expected_response
        assert "201" not in expected_response

        required_fields = ["username", "email"]
        remaining_required = [f for f in required_fields if f in payload]

        assert len(remaining_required) == len(required_fields) - 1
