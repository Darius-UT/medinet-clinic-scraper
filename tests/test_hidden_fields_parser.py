from medinet_scraper.parsers.hidden_fields_parser import (
    parse_hidden_fields,
    validate_required_hidden_fields,
)


def test_parse_hidden_fields_should_extract_webforms_fields():
    html = """
    <html>
      <body>
        <form id="Form">
          <input type="hidden" name="__VIEWSTATE" value="viewstate-value" />
          <input type="hidden" name="__EVENTVALIDATION" value="eventvalidation-value" />
          <input type="hidden" name="__VIEWSTATEGENERATOR" value="generator-value" />
          <input type="hidden" name="__EVENTTARGET" value="" />
          <input type="hidden" name="__EVENTARGUMENT" value="" />
        </form>
      </body>
    </html>
    """

    fields = parse_hidden_fields(html)

    assert fields["__VIEWSTATE"] == "viewstate-value"
    assert fields["__EVENTVALIDATION"] == "eventvalidation-value"
    assert fields["__VIEWSTATEGENERATOR"] == "generator-value"


def test_validate_required_hidden_fields_should_pass_when_required_fields_exist():
    fields = {
        "__VIEWSTATE": "viewstate-value",
        "__EVENTVALIDATION": "eventvalidation-value",
    }

    validate_required_hidden_fields(fields)


def test_validate_required_hidden_fields_should_raise_when_missing_required_fields():
    fields = {
        "__VIEWSTATE": "viewstate-value",
    }

    try:
        validate_required_hidden_fields(fields)
    except ValueError as exc:
        assert "__EVENTVALIDATION" in str(exc)
    else:
        raise AssertionError("Expected ValueError but no exception was raised.")