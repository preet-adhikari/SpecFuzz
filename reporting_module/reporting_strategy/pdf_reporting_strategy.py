from datetime import datetime
import os
from typing import Any

from fpdf import FPDF

from reporting_module.reporting_strategy.base import ReportingStrategy
from shared.dto_contracts import TestRunResults


class PDFReportingStrategy(ReportingStrategy):
    def __init__(self, report_directory: str = "pdf_reports") -> None:
        self._report_directory = report_directory

    def generate_report(self, result: TestRunResults) -> Any:
        self._create_folder()
        file_name = f"{result.test_run_id}.pdf"
        output_filepath = self._report_directory + "/" + file_name

        try:
            parsed_utc_date = datetime.fromisoformat(result.timestamp)
            local_date = parsed_utc_date.astimezone()
            readable_timestamp = local_date.strftime("%B %d, %Y at %I:%M %p")
        except ValueError:
            readable_timestamp = result.timestamp

        pdf = FPDF()
        pdf.add_page()

        # Header
        pdf.set_font("courier", "B", 14) 
        pdf.cell(0, 8, "SpecFuzz Execution Report", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("courier", "", 10)
        pdf.cell(0, 5, f"Run ID : {result.test_run_id}", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 5, f"Seed   : {result.random_seed}", new_x="LMARGIN", new_y="NEXT")
        pdf.cell(0, 8, "", new_x="LMARGIN", new_y="NEXT")  # Spacer

        # Summary
        pdf.set_font("courier", "B", 12)
        pdf.cell(0, 8, "Execution Summary:", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("courier", "", 10)
        pdf.cell(
            0,
            6,
            f"Timestamp              : {readable_timestamp}",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.cell(
            0,
            6,
            f"Total Endpoints Tested : {result.total_endpoints}",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.cell(
            0,
            6,
            f"Total Requests Sent    : {result.total_requests}",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.cell(
            0,
            6,
            f"Pass Rate              : {result.passed_percentage}%",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.cell(0, 10, "", new_x="LMARGIN", new_y="NEXT")  # Space

        # Test case breakdown
        pdf.set_font("courier", "B", 12)
        pdf.cell(0, 8, "Test Case Breakdown:", new_x="LMARGIN", new_y="NEXT")

        pdf.set_font("courier", "", 9) 

        with pdf.table(
            borders_layout="ALL",
            cell_fill_color=(240, 240, 240),
            cell_fill_mode="ROWS",
            text_align=("CENTER", "CENTER", "LEFT", "CENTER", "CENTER"),
            col_widths=(10, 10, 60, 10, 10),
        ) as table:

            header = table.row()
            header.cell("Status")
            header.cell("Method")
            header.cell("Endpoint")
            header.cell("Code")
            header.cell("Time(ms)")

            for detail in result.test_case_details:
                data_row = table.row()

                if detail.validation_passed:
                    pdf.set_text_color(40, 167, 69)
                    status_text = "PASS"
                else:
                    pdf.set_text_color(220, 53, 69)
                    status_text = "FAIL"

                data_row.cell(status_text)

                pdf.set_text_color(0, 0, 0)

                data_row.cell(detail.method)
                data_row.cell(detail.endpoint)
                data_row.cell(str(detail.response_status_code))
                data_row.cell(f"{detail.response_time_taken:.1f}")

        pdf.output(str(output_filepath))

    def _create_folder(self) -> None:
        os.makedirs(self._report_directory, exist_ok=True)
