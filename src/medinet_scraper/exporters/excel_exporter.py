from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
from pandas.errors import EmptyDataError
from openpyxl.utils import get_column_letter

from medinet_scraper.config import project_path


class ExcelExporter:
    def __init__(
        self,
        settings: dict[str, Any],
        *,
        logger: logging.Logger | None = None,
    ) -> None:
        self.settings = settings
        self.logger = logger or logging.getLogger(__name__)

        self.output_settings = settings.get("output", {})
        self.encoding = self.output_settings.get("encoding", "utf-8-sig")

        self.list_records_path = self.output_settings.get(
            "list_records_path",
            "data/interim/list_records.csv",
        )
        self.detail_records_path = self.output_settings.get(
            "detail_records_path",
            "data/interim/detail_records.csv",
        )
        self.errors_path = self.output_settings.get(
            "errors_path",
            "data/interim/crawl_errors.csv",
        )
        self.excel_path = self.output_settings.get(
            "excel_path",
            "data/output/medinet_clinics.xlsx",
        )

        sheets = self.output_settings.get("excel_sheets", {})
        self.sheet_all = sheets.get("all_records", "all_records")
        self.sheet_summary = sheets.get("summary", "summary")
        self.sheet_errors = sheets.get("errors", "errors")
        self.sheet_raw_list = sheets.get("raw_list_records", "raw_list_records")
        self.sheet_raw_detail = sheets.get("raw_detail_records", "raw_detail_records")

    def export(self) -> Path:
        self.logger.info("Start exporting Excel file.")

        list_df = self._read_csv(self.list_records_path)
        detail_df = self._read_csv(self.detail_records_path)
        errors_df = self._read_csv(self.errors_path)

        all_df = self._build_all_records(list_df, detail_df)
        summary_df = self._build_summary(list_df, detail_df, errors_df, all_df)

        output_path = project_path(self.excel_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
            all_df.to_excel(writer, sheet_name=self.sheet_all, index=False)
            summary_df.to_excel(writer, sheet_name=self.sheet_summary, index=False)
            errors_df.to_excel(writer, sheet_name=self.sheet_errors, index=False)
            list_df.to_excel(writer, sheet_name=self.sheet_raw_list, index=False)
            detail_df.to_excel(writer, sheet_name=self.sheet_raw_detail, index=False)

            self._format_workbook(writer)

        self.logger.info("Excel exported: %s", output_path)

        return output_path

    def _read_csv(self, path: str) -> pd.DataFrame:
        absolute_path = project_path(path)

        if not absolute_path.exists():
            return pd.DataFrame()

        if absolute_path.stat().st_size == 0:
            return pd.DataFrame()

        try:
            df = pd.read_csv(absolute_path, encoding=self.encoding, dtype=str)
        except EmptyDataError:
            return pd.DataFrame()

        return df.fillna("")

    def _build_all_records(
        self,
        list_df: pd.DataFrame,
        detail_df: pd.DataFrame,
    ) -> pd.DataFrame:
        if list_df.empty:
            return detail_df.copy()

        if detail_df.empty:
            result = list_df.copy()
            result["crawl_status"] = ""
            result["crawl_error"] = ""
            return result

        merge_keys = self._choose_merge_keys(list_df, detail_df)

        if not merge_keys:
            result = list_df.copy()
            result["detail_merge_note"] = "No common merge key found."
            return result

        result = list_df.merge(
            detail_df,
            on=merge_keys,
            how="left",
            suffixes=("", "_detail"),
        )

        return self._reorder_columns(result)

    @staticmethod
    def _choose_merge_keys(
        list_df: pd.DataFrame,
        detail_df: pd.DataFrame,
    ) -> list[str]:
        candidates = [
            ["ma_co_so"],
            ["so_giay_phep"],
            ["ten_co_so", "source_page"],
        ]

        for keys in candidates:
            if all(key in list_df.columns for key in keys) and all(
                key in detail_df.columns for key in keys
            ):
                return keys

        return []

    @staticmethod
    def _reorder_columns(df: pd.DataFrame) -> pd.DataFrame:
        preferred_columns = [
            "stt",
            "ten_co_so",
            "so_giay_phep_raw",
            "so_giay_phep",
            "ma_so_doanh_nghiep",
            "dia_chi",
            "ngay_cap",
            "tinh_trang",
            "ma_co_so",
            "so_cchn",
            "nguoi_phu_trach_chuyen_mon_ky_thuat",
            "pham_vi_hoat_dong",
            "lich_lam_viec",
            "danh_sach_nhan_su_raw",
            "danh_muc_ky_thuat_raw",
            "source_page",
            "detail_event_target",
            "license_event_target",
            "list_raw_html_path",
            "detail_raw_html_path",
            "crawl_status",
            "crawl_error",
            "list_crawled_at",
            "detail_crawled_at",
            "detail_raw_text",
        ]

        existing_preferred = [column for column in preferred_columns if column in df.columns]
        remaining = [column for column in df.columns if column not in existing_preferred]

        return df[existing_preferred + remaining]

    def _build_summary(
        self,
        list_df: pd.DataFrame,
        detail_df: pd.DataFrame,
        errors_df: pd.DataFrame,
        all_df: pd.DataFrame,
    ) -> pd.DataFrame:
        rows: list[dict[str, Any]] = [
            {
                "metric": "exported_at",
                "value": datetime.now().isoformat(timespec="seconds"),
            },
            {
                "metric": "total_list_records",
                "value": len(list_df),
            },
            {
                "metric": "total_detail_records",
                "value": len(detail_df),
            },
            {
                "metric": "total_all_records",
                "value": len(all_df),
            },
            {
                "metric": "total_errors",
                "value": len(errors_df),
            },
        ]

        if "tinh_trang" in list_df.columns:
            for status, count in list_df["tinh_trang"].value_counts().items():
                rows.append(
                    {
                        "metric": f"status::{status}",
                        "value": int(count),
                    }
                )

        if "nguoi_phu_trach_chuyen_mon_ky_thuat" in all_df.columns:
            missing_count = (
                all_df["nguoi_phu_trach_chuyen_mon_ky_thuat"].fillna("").str.strip() == ""
            ).sum()

            rows.append(
                {
                    "metric": "missing_nguoi_phu_trach_chuyen_mon_ky_thuat",
                    "value": int(missing_count),
                }
            )

        return pd.DataFrame(rows)

    @staticmethod
    def _format_workbook(writer: pd.ExcelWriter) -> None:
        workbook = writer.book

        for worksheet in workbook.worksheets:
            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for column_cells in worksheet.columns:
                column_letter = get_column_letter(column_cells[0].column)
                max_length = 0

                for cell in column_cells:
                    value = "" if cell.value is None else str(cell.value)
                    max_length = max(max_length, len(value))

                width = min(max(max_length + 2, 12), 60)
                worksheet.column_dimensions[column_letter].width = width