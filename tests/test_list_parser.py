from medinet_scraper.parsers.list_parser import (
    parse_current_page,
    parse_list_records,
    parse_next_page_link,
    parse_pager_links,
)


SAMPLE_HTML = """
<html>
  <body>
    <table id="dnn_ctr422_TimKiemGPHD_grvGPHN">
      <tr align="center">
        <th>STT</th>
        <th>Tên cơ sở</th>
        <th>Số giấy phép</th>
        <th>Địa chỉ</th>
        <th>Ngày cấp</th>
        <th>Tình trạng</th>
        <th class="hideGridColumn">Mã cơ sở</th>
        <th class="hideGridColumn">Số CCHN</th>
      </tr>
      <tr>
        <td>1</td>
        <td>
          <a href="javascript:__doPostBack('dnn$ctr422$TimKiemGPHD$grvGPHN$ctl02$btnTenCoSo','')">
            Hộ kinh doanh Hoàng Hải
          </a>
        </td>
        <td>
          <a href="javascript:__doPostBack('dnn$ctr422$TimKiemGPHD$grvGPHN$ctl02$btnSoGiayPhep','')">
            00223/HCM-GPHĐ
            - Mã số DN/Đơn vị phụ thuộc của DN hoặc số GCN ĐKKD: 41C8004004
          </a>
        </td>
        <td>30 Lý Chính Thắng, Phường 8, Quận 3, TP Hồ Chí Minh</td>
        <td>24/03/2023</td>
        <td>Đang hoạt động</td>
        <td class="hideGridColumn">34107</td>
        <td class="hideGridColumn">000057/HCM-CCHN</td>
      </tr>
    </table>

    <ul class="pagination hidden-xs pull-right">
      <li>
        <a href="javascript:__doPostBack('dnn$ctr422$TimKiemGPHD$rptPager$ctl00$lnkPage','')">Trang đầu</a>
      </li>
      <li>
        <a class="aspNetDisabled">1</a>
      </li>
      <li>
        <a href="javascript:__doPostBack('dnn$ctr422$TimKiemGPHD$rptPager$ctl02$lnkPage','')">2</a>
      </li>
      <li>
        <a href="javascript:__doPostBack('dnn$ctr422$TimKiemGPHD$rptPager$ctl12$lnkPage','')">Trang cuối</a>
      </li>
    </ul>
  </body>
</html>
"""


def test_parse_list_records_should_extract_table_rows():
    records = parse_list_records(SAMPLE_HTML, source_page=1)

    assert len(records) == 1

    record = records[0]

    assert record["stt"] == 1
    assert record["ten_co_so"] == "Hộ kinh doanh Hoàng Hải"
    assert record["so_giay_phep"] == "00223/HCM-GPHĐ"
    assert record["ma_so_doanh_nghiep"] == "41C8004004"
    assert record["dia_chi"] == "30 Lý Chính Thắng, Phường 8, Quận 3, TP Hồ Chí Minh"
    assert record["ngay_cap"] == "24/03/2023"
    assert record["tinh_trang"] == "Đang hoạt động"
    assert record["ma_co_so"] == "34107"
    assert record["so_cchn"] == "000057/HCM-CCHN"
    assert (
        record["detail_event_target"]
        == "dnn$ctr422$TimKiemGPHD$grvGPHN$ctl02$btnTenCoSo"
    )
    assert (
        record["license_event_target"]
        == "dnn$ctr422$TimKiemGPHD$grvGPHN$ctl02$btnSoGiayPhep"
    )


def test_parse_pager_links_should_extract_pagination_links():
    links = parse_pager_links(SAMPLE_HTML)

    assert len(links) == 4
    assert links[1].label == "1"
    assert links[1].is_disabled is True
    assert links[2].label == "2"
    assert links[2].event_target == "dnn$ctr422$TimKiemGPHD$rptPager$ctl02$lnkPage"


def test_parse_current_page_should_return_disabled_numeric_page():
    current_page = parse_current_page(SAMPLE_HTML)

    assert current_page == 1


def test_parse_next_page_link_should_return_next_numeric_page():
    next_page = parse_next_page_link(SAMPLE_HTML)

    assert next_page is not None
    assert next_page.page_number == 2
    assert next_page.event_target == "dnn$ctr422$TimKiemGPHD$rptPager$ctl02$lnkPage"