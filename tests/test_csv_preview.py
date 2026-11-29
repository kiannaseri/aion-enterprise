import pytest

from app.imports.csv_preview import CSVPreviewError, parse_csv_preview


HEADER = (
    "operation_date,region,product,units_sold,revenue_irr,production_units,"
    "scrap_units,inventory_units\n"
)
ROWS = (
    "2026-01-01,North,Black Tea 500g,10,1000,12,1,20\n"
    "2026-01-02,South,Green Tea 200g,20,2000,25,2,30\n"
)


def test_csv_preview_returns_bounded_summary_without_persisting():
    result = parse_csv_preview((HEADER + ROWS).encode("utf-8"))
    assert result["accepted"] is True
    assert result["persisted"] is False
    assert result["data_mode"] == "uploaded_preview_unstored"
    assert result["row_count"] == 2
    assert result["date_range"] == {"start": "2026-01-01", "end": "2026-01-02"}
    assert result["totals"]["units_sold"] == 30
    assert result["totals"]["revenue_irr"] == 3000
    assert result["totals"]["scrap_rate_percent"] == 8.11
    assert len(result["preview"]) == 2


@pytest.mark.parametrize("bad_rows", [
    "2026-02-30,North,Black Tea 500g,10,1000,12,1,20\n",
    "2026-01-01,North,Black Tea 500g,-1,1000,12,1,20\n",
    "2026-01-01,North,=HYPERLINK(1),10,1000,12,1,20\n",
    "2026-01-01,North,Black Tea 500g,10,1000,12,13,20\n",
    "2026-01-01,North,Black Tea 500g,10,1000,12,1\n",
])
def test_csv_preview_rejects_invalid_rows(bad_rows):
    with pytest.raises(CSVPreviewError):
        parse_csv_preview((HEADER + bad_rows).encode("utf-8"))


def test_csv_preview_rejects_duplicate_records():
    with pytest.raises(CSVPreviewError, match="duplicate"):
        parse_csv_preview((HEADER + ROWS.splitlines(keepends=True)[0] * 2).encode("utf-8"))


def test_csv_preview_rejects_header_mismatch_and_formula_cells():
    with pytest.raises(CSVPreviewError, match="headers"):
        parse_csv_preview(b"date,product\n2026-01-01,tea\n")
    with pytest.raises(CSVPreviewError, match="formula-like"):
        parse_csv_preview((HEADER + "2026-01-01,North,Tea,10,=1+1,12,1,20\n").encode())


def test_csv_preview_rejects_oversize_upload_and_empty_file():
    with pytest.raises(CSVPreviewError, match="5 MB"):
        parse_csv_preview(b"x" * (5 * 1024 * 1024 + 1))
    with pytest.raises(CSVPreviewError, match="empty"):
        parse_csv_preview(b"")


def test_csv_preview_enforces_row_limit():
    rows = [f"2026-01-01,North,Product {index},1,1,2,0,1" for index in range(10_001)]
    payload = (HEADER + chr(10).join(rows) + chr(10)).encode()
    with pytest.raises(CSVPreviewError, match="row limit"):
        parse_csv_preview(payload)



def test_csv_preview_ignores_blank_records_when_enforcing_row_limit():
    blank_records = ",,,,,,,\n" * 10_001
    payload = (HEADER + blank_records + ROWS.splitlines(keepends=True)[0]).encode("utf-8")
    result = parse_csv_preview(payload)
    assert result["row_count"] == 1


def test_csv_preview_rejects_control_characters_in_text_fields():
    bad_row = "2026-01-01,North\x00Zone,Black Tea 500g,10,1000,12,1,20\n"
    with pytest.raises(CSVPreviewError, match="control character"):
        parse_csv_preview((HEADER + bad_row).encode("utf-8"))
