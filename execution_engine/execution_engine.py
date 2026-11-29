import requests
from execution_engine.execution_engine_request_data import ExecutionEngineRequestData

from requests.exceptions import Timeout, TooManyRedirects, RequestException
import time

from execution_engine.execution_result import ExecutionResult


class ExecutionEngine:
    # Initializing objects for the Execution Engine
    def __init__(
        self,
        max_response_bytes: int = 5 * 1024 * 1024,  # 5 MB safety cap
        chunk_size: int = 8192,  # 8 KB chunks
    ):
        self._session = requests.Session()
        self._timeout = (3, 7)  # 3 seconds to connect, 7 seconds to read
        self._max_response_bytes = max_response_bytes
        self._chunk_size = chunk_size

    def automate_http_request(self, payload: ExecutionEngineRequestData):
        # To ensure isolation
        self._session.cookies.clear()
        start = time.perf_counter_ns()
        try:
            with self._session.request(
                method=payload.method,
                headers=payload.headers,
                url=payload.url,
                json=payload.payload,
                timeout=self._timeout,
                stream=True,
            ) as response:

                content_length = response.headers.get("Content-Length")
                if content_length is not None:
                    try:
                        if int(content_length) > self._max_response_bytes:
                            end = time.perf_counter_ns()
                            return ExecutionResult(
                                is_success=False,
                                status_code=response.status_code,
                                response_time=(end - start) / 1_000_000,
                                response_header=dict(response.headers),
                                response_body=None,
                                response_url=response.url,
                                error_message=(
                                    f"Response Content-Length ({content_length} bytes) "
                                    f"exceeds limit of {self._max_response_bytes} bytes."
                                ),
                                is_retryable=False,
                            )
                    except ValueError:
                        # Malformed Content-Length header
                        pass

                buffer = bytearray()
                for chunk in response.iter_content(chunk_size=self._chunk_size):
                    if not chunk:
                        continue

                    if len(buffer) + len(chunk) > self._max_response_bytes:
                        end = time.perf_counter_ns()
                        return ExecutionResult(
                            is_success=False,
                            status_code=response.status_code,
                            response_time=(end - start) / 1_000_000,
                            response_header=dict(response.headers),
                            response_body=None,
                            response_url=response.url,
                            error_message=(
                                f"Response body exceeded maximum size limit "
                                f"of {self._max_response_bytes} bytes."
                            ),
                            is_retryable=False,
                        )

                    buffer.extend(chunk)

                end = time.perf_counter_ns()
                elapsed_time_ms = (end - start) / 1_000_000
                return ExecutionResult(
                    is_success=response.ok,
                    status_code=response.status_code,
                    response_time=elapsed_time_ms,
                    response_header=dict(response.headers),
                    response_body=bytes(buffer),
                    response_url=response.url,
                )

        except Timeout as e:
            end = time.perf_counter_ns()
            elapsed_ms = (end - start) / 1_000_000
            return ExecutionResult(
                is_success=False,
                status_code=None,
                response_time=elapsed_ms,
                error_message=f"Timeout: {str(e)}",
                is_retryable=True,
            )

        except TooManyRedirects as e:
            end = time.perf_counter_ns()
            elapsed_ms = (end - start) / 1_000_000
            return ExecutionResult(
                is_success=False,
                status_code=None,
                response_time=elapsed_ms,
                error_message=f"Too Many Redirects: {str(e)}",
                is_retryable=False,
            )

        except RequestException as e:
            end = time.perf_counter_ns()
            elapsed_ms = (end - start) / 1_000_000
            return ExecutionResult(
                is_success=False,
                status_code=None,
                response_time=elapsed_ms,
                error_message=f"Connection Error: {str(e)}",
                is_retryable=True,
            )
