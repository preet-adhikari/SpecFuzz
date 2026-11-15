import base64
import os
from typing import Callable, Dict, Optional


class SecurityInjector:
    def __init__(self):
        self.credentials = {
            "BASIC": os.getenv("BASIC_AUTH", "Basic kratos:sparta123"),
            "APIKEY": os.getenv("API_KEY", "spartan_key_123"),
            "BEARER": os.getenv("BEARER_TOKEN", "Bearer static_jwt_123"),
            "OAUTH": os.getenv("OAUTH_TOKEN", "Bearer oauth_access_token_456"),
        }

        self._injectors: Dict[str, Callable[[], Optional[str]]] = {
            "<INJECT_MISSING>": self._inject_missing,
            "<INJECT_BASICAUTH_HERE>": self._inject_basic,
            "<INJECT_GARBAGE>": self._inject_garbage,
            "<INJECT_BEARER_HERE>": self._inject_bearer,
            "<INJECT_OAUTH2_HERE>": self._inject_oauth,
            "<INJECT_APIKEYAUTH_HERE>": self._inject_apikey,
        }

    def process_headers(self, security_instructions: list) -> dict:
        """Translates security tags to HTTP headers"""
        security_headers = {}

        for instruction in security_instructions:
            key_name = instruction.get("key_name", "Authorization")
            inject_tag = instruction.get("inject_token")

            handler_function = self._injectors.get(inject_tag)

            if handler_function:
                header_value = handler_function()

                if header_value is not None:
                    security_headers[key_name] = header_value

        return security_headers

    def _inject_missing(self) -> Optional[str]:
        return None  

    def _inject_basic(self) -> Optional[str]:
        raw_credentials = self.credentials.get("BASIC")
        if not raw_credentials:
            return None

        encoded_bytes = base64.b64encode(raw_credentials.encode("utf-8"))
        encoded_token = encoded_bytes.decode("utf-8")

        return f"Basic {encoded_token}"

    def _inject_bearer(self) -> Optional[str]:
        return self.credentials.get("BEARER")

    def _inject_oauth(self) -> Optional[str]:
        return self.credentials.get("OAUTH")

    def _inject_apikey(self) -> Optional[str]:
        return self.credentials.get("APIKEY")

    def _inject_garbage(self) -> Optional[str]:
        return "Malformed !@#GARBAGE_TOKEN#@! 12345"
