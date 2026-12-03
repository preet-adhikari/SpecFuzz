from unittest.mock import MagicMock,patch

from execution_engine.execution_engine import ExecutionEngine
from execution_engine.execution_engine_request_data import ExecutionEngineRequestData


class TestUnitExecutionEngineStreaming:

    def test_execution_engine_reads_streamed_chunks_and_closes_connection(self):
        # Arrange
        engine = ExecutionEngine()
        request_data = ExecutionEngineRequestData(
            method="GET",
            url="http://127.0.0.1:1/characters",
            headers={"Accept": "application/json"},
        )

        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.headers = {"Content-Type": "application/json"}
        mock_response.url = request_data.url
        mock_response.iter_content.return_value = iter([b'{"name": ', b'"Kratos"}'])
        mock_response.__enter__.return_value = mock_response
        mock_response.__exit__.return_value = False

        # Act
        with patch.object(
            engine._session, "request", return_value=mock_response
        ) as mock_request:
            result = engine.automate_http_request(request_data)

        # Assert
        mock_request.assert_called_once()
        _, call_kwargs = mock_request.call_args
        assert call_kwargs.get("stream") is True, "Request must enable stream=True"

        assert result.is_success is True
        assert result.status_code == 200
        assert result.response_body == b'{"name": "Kratos"}'

        assert (
            mock_response.__exit__.called or mock_response.close.called
        ), "Streamed response must be closed to avoid socket leaks"

    def test_unit_execution_engine_aborts_oversized_stream_before_exhausting_memory(self):
        # Arrange
        engine = ExecutionEngine()
        request_data = ExecutionEngineRequestData(
            method="GET",
            url="http://127.0.0.1:1/huge-payload",
        )

        chunks_read = 0

        def huge_chunk_generator(chunk_size=8192):
            nonlocal chunks_read
            for _ in range(50):  # Simulates a 50 MB stream (50 x 1 MB)
                chunks_read += 1
                yield b"a" * (1024 * 1024)

        mock_response = MagicMock()
        mock_response.ok = True
        mock_response.status_code = 200
        mock_response.headers = {
            "Content-Type": "application/json"
        }  # No Content-Length
        mock_response.url = request_data.url
        mock_response.iter_content.side_effect = huge_chunk_generator
        mock_response.__enter__.return_value = mock_response
        mock_response.__exit__.return_value = False

        # Act
        with patch.object(
            engine._session, "request", return_value=mock_response
        ) as mock_request:
            result = engine.automate_http_request(request_data)

        # Assert
        mock_request.assert_called_once()
        _, call_kwargs = mock_request.call_args
        assert call_kwargs.get("stream") is True

        assert chunks_read > 0, "Engine never read from iter_content()"
        assert (
            chunks_read < 50
        ), f"Engine drained all {chunks_read} MB instead of aborting!"


        assert result.is_success is False
        assert result.response_body is None
        assert result.error_message is not None
        assert result.is_retryable is False

        assert mock_response.__exit__.called or mock_response.close.called
