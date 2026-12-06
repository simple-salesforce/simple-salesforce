"""Bulk API 2.0 CSV header validation."""

import pytest

from simple_salesforce import Salesforce
from simple_salesforce.exceptions import SalesforceBulkV2LoadError


@pytest.mark.parametrize("operation", ["insert", "delete"])
@pytest.mark.parametrize("contents", ["", "\n"])
def test_csv_without_header_raises_load_error(tmp_path, operation, contents):
    """Report a missing header before making an HTTP request."""
    filename = tmp_path / "accounts.csv"
    filename.write_text(contents, encoding="utf-8")
    sf = Salesforce(instance_url="https://example.com", session_id="test")
    upload = getattr(sf.bulk2.Account, operation)

    with pytest.raises(SalesforceBulkV2LoadError, match="CSV must contain a header"):
        upload(csv_file=str(filename))


@pytest.mark.parametrize("operation", ["insert", "delete"])
def test_csv_with_only_header_creates_no_jobs(tmp_path, operation):
    """Keep header-only uploads as no-ops."""
    filename = tmp_path / "accounts.csv"
    filename.write_text("Id\n", encoding="utf-8")
    sf = Salesforce(instance_url="https://example.com", session_id="test")
    upload = getattr(sf.bulk2.Account, operation)

    assert upload(csv_file=str(filename)) == []
