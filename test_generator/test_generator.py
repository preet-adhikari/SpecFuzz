import pprint
import sys

from parsers.parsed_endpoint_data import ParsedDataPackage
from test_generator.fuzzing_strategy import FuzzingStrategy
import random
import time


class TestGenerator:
    __test__ = False

    def __init__(self, strategy: FuzzingStrategy, seed: int | None = None):
        self._strategy = strategy

        # Storing seed so the user can see which random seed ran the fuzzing process
        if seed is None:
            seed = int(time.time())

        self._seed = seed
        # Setting the seed here
        random.seed(self._seed)

    @property
    def current_seed(self):
        return self._seed

    def set_strategy(self, strategy: FuzzingStrategy):
        self._strategy = strategy

    def generate_test_cases(self, parsed_endpoint_data: ParsedDataPackage) -> list:
        # Main data where all of the tests reside
        test_suite = []

        for operation in parsed_endpoint_data.operations:

            raw_request_body = operation.request_body or {}

            request_body = (
                raw_request_body.get("content", {})
                .get("application/json", {})
                .get("schema", {})
            )
            if not request_body:
                request_body = {}

            # Creating 5 test cases for now
            # for i in range(5):
            for i in range(1):
                path_params = self._strategy.generate_path_params(operation.parameters)
                fuzzed_endpoint = operation.path.format(**path_params)

                payload, expected_response = self._strategy.generate_payload(
                    request_body, operation.response or {}, operation.method
                )

                # Attach security placeholders here
                security_instructions = []
                if operation.security:
                    primary_requirement = operation.security[0]
                    for scheme in primary_requirement.schemes:
                        mechanics = scheme.mechanics or {}
                        security_instructions.append(
                            {
                                "scheme_name": scheme.scheme_name,
                                "type": mechanics.get("type"),
                                "in": mechanics.get("in", "header"),
                                "key_name": mechanics.get("name", "Authorization"),
                                "scopes": scheme.applied_scopes,
                                "inject_token": f"<INJECT_{scheme.scheme_name.upper()}_HERE>",
                            }
                        )

                # base_url = "http://localhost:8080" # Keeping this as default for now
                base_url = "http://127.0.0.1:8000"
                if operation.servers is not None and operation.servers:
                    if isinstance(operation.servers, list):
                        base_url = operation.servers[0].url
                    # If the parser hands a single ServerData object directly
                    else:
                        base_url = operation.servers.url

                full_endpoint_url = f"{base_url}{fuzzed_endpoint}"

                # Final test suite
                test_case = {
                    "endpoint": full_endpoint_url,
                    "method": operation.method,
                    "payload": payload,
                    "expected_response": expected_response,
                    "security": security_instructions,
                }
                test_suite.append(test_case)

                # Unauthenticated Request Test
                successful_response_codes = [
                    request_code
                    for request_code in expected_response.keys()
                    if request_code.startswith("2")
                ]

                if operation.security and successful_response_codes:
                    mutated_security_instructions = []

                    for instruction in security_instructions:
                        mutated_instruction = instruction.copy()
                        mutated_instruction["inject_token"] = "<INJECT_MISSING>"
                        mutated_security_instructions.append(mutated_instruction)

                    unauthenticated_request_test_case = {
                        "endpoint": full_endpoint_url,
                        "method": operation.method,
                        "payload": payload,
                        "expected_response": {
                            "401": {"description": "Not Authorized", "content": {}}
                        },
                        "security": mutated_security_instructions,
                    }

                    test_suite.append(unauthenticated_request_test_case)

                    mutated_security_instructions_garbage = []

                    for instruction in security_instructions:
                        mutated_instruction = instruction.copy()
                        mutated_instruction["inject_token"] = "<INJECT_GARBAGE>"
                        mutated_security_instructions_garbage.append(mutated_instruction)

                    garbage_request_test_case = {
                        "endpoint": full_endpoint_url,
                        "method": operation.method,
                        "payload": payload,
                        "expected_response": {
                            "401": {"description": "Not Authorized", "content": {}}
                        },
                        "security": mutated_security_instructions_garbage,
                    }

                    test_suite.append(garbage_request_test_case)
        return test_suite
