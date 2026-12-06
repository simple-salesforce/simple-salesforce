"""Bulk API query terminal status regressions."""

from unittest.mock import patch

import pytest

from simple_salesforce import Salesforce
from simple_salesforce.exceptions import SalesforceGeneralError


@pytest.mark.parametrize("operation", ["query", "query_all"])
@pytest.mark.parametrize(
    ("state", "message", "expected"),
    [
        ("NotProcessed", "Batch was aborted", "Batch was aborted"),
        ("NotProcessed", None, "Query batch ended with state NotProcessed"),
        ("Failed", None, "Query batch ended with state Failed"),
    ],
)
def test_unsuccessful_bulk_query_reports_status(operation, state, message, expected):
    """Surface the terminal status without fetching nonexistent results."""
    contact = Salesforce(instance_url="https://example.com", session_id="test").bulk.Contact
    batch = {"id": "Batch-1", "jobId": "Job-1", "state": state}
    if message is not None:
        batch["stateMessage"] = message

    with (
        patch.object(contact, "_create_job", return_value={"id": "Job-1"}),
        patch.object(contact, "_add_batch", return_value=batch),
        patch.object(contact, "_close_job"),
        patch.object(contact, "_get_batch", return_value=batch),
        patch.object(contact, "_get_batch_results", return_value=iter(())) as results,
    ):
        with pytest.raises(SalesforceGeneralError) as caught:
            getattr(contact, operation)("SELECT Id FROM Contact")
        results.assert_not_called()

    assert caught.value.status == state
    assert caught.value.content == expected
