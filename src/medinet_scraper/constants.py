from __future__ import annotations

BASE_URL = "http://thongtin.medinet.org.vn"
LICENSE_PATH = "/Giấy-phép-hoạt-động"
LICENSE_URL = f"{BASE_URL}{LICENSE_PATH}"

FORM_ID = "Form"
LIST_TABLE_ID = "dnn_ctr422_TimKiemGPHD_grvGPHN"
PAGER_CONTAINER_CSS = "ul.pagination"

DEFAULT_ENCODING = "utf-8"

HIDDEN_FIELD_NAMES = [
    "StylesheetManager_TSSM",
    "ScriptManager_TSM",
    "__EVENTTARGET",
    "__EVENTARGUMENT",
    "__VIEWSTATE",
    "__VIEWSTATEGENERATOR",
    "__VIEWSTATEENCRYPTED",
    "__EVENTVALIDATION",
    "ScrollTop",
    "__dnnVariable",
]

REQUIRED_WEBFORMS_FIELDS = [
    "__VIEWSTATE",
    "__EVENTVALIDATION",
]

LIST_COLUMNS = [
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
    "detail_event_target",
    "license_event_target",
    "source_page",
]

DETAIL_COLUMNS = [
    "nguoi_phu_trach_chuyen_mon_ky_thuat",
    "pham_vi_hoat_dong",
    "lich_lam_viec",
    "danh_sach_nhan_su_raw",
    "danh_muc_ky_thuat_raw",
    "detail_raw_text",
    "detail_raw_html_path",
]

TECHNICAL_COLUMNS = [
    "crawl_status",
    "crawl_error",
    "crawled_at",
]

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/148.0.0.0 Safari/537.36"
    ),
    "Accept": (
        "text/html,application/xhtml+xml,application/xml;q=0.9,"
        "image/avif,image/webp,image/apng,*/*;q=0.8"
    ),
    "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Upgrade-Insecure-Requests": "1",
}