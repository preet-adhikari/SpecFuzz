import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from reporting_module.reporting_strategy.pdf_reporting_strategy import (
    PDFReportingStrategy,
)
from shared.dto_contracts import TestCaseDetail, TestRunResults


class TestUnitPDFReportingStrategy:
    @patch("os.makedirs")
    def test_unit_pdf_reporting_creates_directory_if_doesnt_exist(self, makedirs):
        # Arrange
        dummy_detail = TestCaseDetail(
            endpoint="/api/v1/auth",
            method="POST",
            attempts=1,
            response_status_code="401",
            response_time_taken=120.5,
            validation_passed=False,
        )

        test_results = TestRunResults(
            test_run_id="test-run-999",
            timestamp="2026-11-06T12:00:00Z",
            crash_count=0,
            total_endpoints=1,
            total_requests=1,
            passed_percentage=0.0,
            random_seed=42,
            test_case_details=[dummy_detail],
        )
        fake_path_to_folder = "pdf_folder_path"

        sut = PDFReportingStrategy(fake_path_to_folder)

        # Act
        sut.generate_report(test_results)

        # Assert
        makedirs.assert_called_once_with(fake_path_to_folder, exist_ok=True)

    def test_unit_pdf_reporting_generates_a_valid_pdf_report(self):
        # Arrange
        dummy_detail = TestCaseDetail(
            endpoint="/api/v1/auth",
            method="POST",
            attempts=1,
            response_status_code="401",
            response_time_taken=120.5,
            validation_passed=False,
        )

        test_results = TestRunResults(
            test_run_id="test-run-999",
            timestamp="2026-11-06T12:00:00Z",
            crash_count=0,
            total_endpoints=1,
            total_requests=1,
            passed_percentage=0.0,
            random_seed=42,
            test_case_details=[dummy_detail],
        )
        fake_path_to_folder = "pdf_folder_path"

        with tempfile.TemporaryDirectory() as temp_dir:
            target = Path(temp_dir) / fake_path_to_folder  
            sut = PDFReportingStrategy(str(target)) 
            expected_file = target / f"{test_results.test_run_id}.pdf" 
            # Act
            sut.generate_report(test_results)

            # Assert
            assert target.is_dir()
            assert expected_file.is_file()
            assert os.path.getsize(expected_file) > 0
            with open(expected_file, "rb") as file:
                pdf_check = file.read(5)
                assert pdf_check == b"%PDF-"
