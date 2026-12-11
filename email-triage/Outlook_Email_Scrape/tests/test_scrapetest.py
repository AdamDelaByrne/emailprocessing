#Harry Duncan - 40402546
#Harry Duncan was resposnsible for this entire file
import json
import os
import tempfile
import json
from pathlib import Path

import pytest

# Supply dummy configuration before importing scrapetest.py.
# This prevents the tests from depending on your real .env file.
TEST_EXPORT_DIR = Path(tempfile.mkdtemp(prefix="scraper-tests-"))

os.environ["AUTH_MODE"] = "delegated"
os.environ["OUTLOOK_CLIENT_ID"] = "test-client-id"
os.environ["OUTLOOK_TENANT_ID"] = "common"
os.environ["ADVISOR_MAILBOXES"] = "advisor@example.edu|Test Advisor"
os.environ["VERIFY_DELEGATED_MAILBOX"] = "false"
os.environ["EXPORT_DIR"] = str(TEST_EXPORT_DIR)

import scrapetest as scraper


# --------------------------------------------------
# EMAIL BODY CLEANING
# --------------------------------------------------

def test_clean_html_email_body():#Harry Duncan - 40402546
    body = {
        "contentType": "html",
        "content": "<p>Hello</p><p>How are you?</p>"
    }

    result = scraper.clean_email_body(body)

    assert "Hello" in result
    assert "How are you?" in result
    assert "<p>" not in result


def test_clean_email_body_removes_scripts_and_styles():#Harry Duncan - 40402546
    body = {
        "contentType": "html",
        "content": (
            "<p>Hello</p>"
            "<script>secret_script()</script>"
            "<style>hidden_style</style>"
        )
    }

    result = scraper.clean_email_body(body)

    assert "Hello" in result
    assert "secret_script" not in result
    assert "hidden_style" not in result


def test_clean_plain_text_email_body():#Harry Duncan - 40402546
    body = {
        "contentType": "text",
        "content": "  Hello student  "
    }

    result = scraper.clean_email_body(body)

    assert result == "Hello student"


def test_empty_email_body_returns_empty_string():#Harry Duncan - 40402546
    assert scraper.clean_email_body(None) == ""
    assert scraper.clean_email_body({}) == ""


# --------------------------------------------------
# STUDENT ID AND MODULE EXTRACTION
# --------------------------------------------------

def test_extract_student_id():#Harry Duncan - 40402546
    result = scraper.extract_student_id(
        "My student ID is 40271670"
    )

    assert result == "40271670"


def test_extract_student_id_returns_none_when_missing():#Harry Duncan - 40402546
    result = scraper.extract_student_id(
        "I need help with my coursework."
    )

    assert result is None


def test_extract_module_code():#Harry Duncan - 40402546
    result = scraper.extract_module_code(
        "Query about CSC2044",
        "I need help with this module."
    )

    assert result == "CSC2044"


def test_extract_module_code_returns_none_when_missing():#Harry Duncan - 40402546
    result = scraper.extract_module_code(
        "General enquiry",
        "I need some assistance."
    )

    assert result is None


# --------------------------------------------------
# SENDER AND RECIPIENT EXTRACTION
# --------------------------------------------------

def test_get_sender():#Harry Duncan - 40402546
    email = {
        "from": {
            "emailAddress": {
                "name": "Aisling Byrne",
                "address": "aisling@example.com"
            }
        }
    }

    result = scraper.get_sender(email)

    assert result["name"] == "Aisling Byrne"
    assert result["address"] == "aisling@example.com"


def test_get_recipients():#Harry Duncan - 40402546
    email = {
        "toRecipients": [
            {
                "emailAddress": {
                    "name": "Dr Fiona Campbell",
                    "address": "fiona@example.com"
                }
            }
        ]
    }

    result = scraper.get_recipients(email)

    assert len(result) == 1
    assert result[0]["name"] == "Dr Fiona Campbell"
    assert result[0]["address"] == "fiona@example.com"


# --------------------------------------------------
# EMAIL FORMATTING AND ID GENERATION
# --------------------------------------------------

def test_generate_email_id():#Harry Duncan - 40402546
    existing_emails = [
        {"id": "DEV-0001"},
        {"id": "DEV-0002"}
    ]

    result = scraper.generate_email_id(existing_emails)

    assert result == "DEV-0003"


def test_format_email():#Harry Duncan - 40402546
    email = {
        "from": {
            "emailAddress": {
                "name": "Aisling Byrne",
                "address": "aisling@example.com"
            }
        },
        "toRecipients": [],
        "subject": "Query about CSC2044",
        "body": {
            "contentType": "text",
            "content": "My student ID is 40271670."
        }
    }

    result = scraper.format_email(
        email,
        "inbox",
        [],
        "advisor@example.edu",
        "Test Advisor"
    )

    assert result["id"] == "DEV-0001"
    assert result["student_name"] == "Aisling Byrne"
    assert result["student_id"] == "40271670"
    assert result["module_code"] == "CSC2044"
    assert result["advisor_email"] == "advisor@example.edu"
    assert result["ai_has_read"] is False


# --------------------------------------------------
# SENDER DOMAIN FILTERING
# --------------------------------------------------

def test_allowed_sender(monkeypatch):#Harry Duncan - 40402546
    monkeypatch.setattr(
        scraper,
        "ALLOWED_EMAIL_DOMAINS",
        {"qub.ac.uk"}
    )

    email = {
        "from": {
            "emailAddress": {
                "address": "student@qub.ac.uk"
            }
        }
    }

    assert scraper.is_allowed_sender(email) is True


def test_rejected_sender(monkeypatch):#Harry Duncan - 40402546
    monkeypatch.setattr(
        scraper,
        "ALLOWED_EMAIL_DOMAINS",
        {"qub.ac.uk"}
    )

    email = {
        "from": {
            "emailAddress": {
                "address": "student@other.com"
            }
        }
    }

    assert scraper.is_allowed_sender(email) is False


# --------------------------------------------------
# MICROSOFT GRAPH REQUESTS
# --------------------------------------------------

def test_get_all_emails_handles_pagination(monkeypatch):#Harry Duncan - 40402546
    responses = [
        {
            "value": [{"id": "email-1"}],
            "@odata.nextLink": "https://graph.microsoft.com/next-page"
        },
        {
            "value": [{"id": "email-2"}]
        }
    ]

    calls = []

    def fake_graph_request(url, params=None):#Harry Duncan - 40402546
        calls.append((url, params))
        return responses.pop(0)

    monkeypatch.setattr(
        scraper,
        "graph_request",
        fake_graph_request
    )

    result = scraper.get_all_emails(
        "advisor@example.edu",
        "inbox"
    )

    assert len(result) == 2
    assert result[0]["id"] == "email-1"
    assert result[1]["id"] == "email-2"
    assert len(calls) == 2
    assert calls[1][1] is None


def test_graph_request_success(monkeypatch):#Harry Duncan - 40402546
    class FakeResponse:
        status_code = 200
        ok = True
        headers = {}

        def json(self):
            return {"value": []}

    monkeypatch.setattr(
        scraper,
        "get_headers",
        lambda: {"Authorization": "Bearer test"}
    )

    monkeypatch.setattr(
        scraper.requests,
        "get",
        lambda *args, **kwargs: FakeResponse()
    )

    result = scraper.graph_request("/me/messages")

    assert result == {"value": []}


def test_graph_request_handles_rate_limiting(monkeypatch):#Harry Duncan - 40402546
    class FakeResponse:
        status_code = 429
        headers = {"Retry-After": "30"}
        text = "Too many requests"

    monkeypatch.setattr(
        scraper,
        "get_headers",
        lambda: {}
    )

    monkeypatch.setattr(
        scraper.requests,
        "get",
        lambda *args, **kwargs: FakeResponse()
    )

    with pytest.raises(RuntimeError, match="429"):
        scraper.graph_request("/me/messages")


# --------------------------------------------------
# JSON FILE STORAGE
# --------------------------------------------------

def test_save_and_load_json(tmp_path):#Harry Duncan - 40402546
    file_path = tmp_path / "emails.json"

    test_data = [
        {"id": "DEV-0001", "subject": "Test email"}
    ]

    scraper.save_json(file_path, test_data)

    result = scraper.load_json(file_path)

    assert result == test_data


def test_load_json_handles_missing_file(tmp_path):#Harry Duncan - 40402546
    file_path = tmp_path / "missing.json"

    result = scraper.load_json(file_path)

    assert result == []


def test_load_json_handles_invalid_json(tmp_path):#Harry Duncan - 40402546
    file_path = tmp_path / "invalid.json"
    file_path.write_text("{invalid}", encoding="utf-8")

    result = scraper.load_json(file_path)

    assert result == []


# --------------------------------------------------
# MAIN SCRAPING FUNCTION
# --------------------------------------------------

def test_scheduled_email_scrape_saves_new_emails(#Harry Duncan - 40402546
    tmp_path, monkeypatch
):
    emails_file = tmp_path / "emails.json"
    processed_file = tmp_path / "processed_email_ids.json"

    emails_file.write_text("[]", encoding="utf-8")
    processed_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr(scraper, "EMAIL_FILE", emails_file)
    monkeypatch.setattr(scraper, "PROCESSED_FILE", processed_file)

    monkeypatch.setattr(
        scraper,
        "ADVISOR_MAILBOXES",
        {"advisor@qub.ac.uk": "Test Advisor"}
    )

    monkeypatch.setattr(
        scraper,
        "AUTH_MODE",
        "delegated"
    )

    monkeypatch.setattr(
        scraper,
        "validate_delegated_mailbox",
        lambda: None
    )

    outlook_email = {
        "id": "graph-email-1",
        "from": {
            "emailAddress": {
                "name": "Test Student",
                "address": "student@qub.ac.uk"
            }
        },
        "toRecipients": [],
        "subject": "Query about CSC2044",
        "body": {
            "contentType": "text",
            "content": "My student ID is 40271670."
        }
    }

    def fake_get_all_emails(mailbox, folder):#Harry Duncan - 40402546
        if folder == "inbox":
            return [outlook_email]
        return []

    monkeypatch.setattr(
        scraper,
        "get_all_emails",
        fake_get_all_emails
    )

    print("Filter enabled:", scraper.ENFORCE_SENDER_DOMAIN_FILTER)
    print("Allowed domains:", scraper.ALLOWED_EMAIL_DOMAINS)
    print("Sender allowed:", scraper.is_allowed_sender(outlook_email))
    

    result = scraper.scheduled_email_scrape()

    saved_emails = scraper.load_json(emails_file)
    processed_ids = scraper.load_json(processed_file)

    assert result["status"] == "success"
    assert result["new_emails"] == 1
    assert len(saved_emails) == 1
    assert saved_emails[0]["student_id"] == "40271670"

    assert (
        "advisor@qub.ac.uk::inbox::graph-email-1"
        in processed_ids
    )


def test_scheduled_email_scrape_skips_duplicates(
    tmp_path, monkeypatch
):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    processed_file = tmp_path / "processed_email_ids.json"

    emails_file.write_text("[]", encoding="utf-8")

    processed_key = (
        "advisor@qub.ac.uk::inbox::graph-email-1"
    )

    processed_file.write_text(
        json.dumps([processed_key]),
        encoding="utf-8"
    )

    monkeypatch.setattr(scraper, "EMAIL_FILE", emails_file)
    monkeypatch.setattr(scraper, "PROCESSED_FILE", processed_file)
    monkeypatch.setattr(
        scraper,
        "ADVISOR_MAILBOXES",
        {"advisor@qub.ac.uk": "Test Advisor"}
    )
    monkeypatch.setattr(scraper, "AUTH_MODE", "delegated")
    monkeypatch.setattr(
        scraper,
        "validate_delegated_mailbox",
        lambda: None
    )

    outlook_email = {
        "id": "graph-email-1",
        "from": {
            "emailAddress": {
                "name": "Test Student",
                "address": "student@qub.ac.uk"
            }
        },
        "toRecipients": [],
        "subject": "Test subject",
        "body": {
            "contentType": "text",
            "content": "Test body"
        }
    }

    monkeypatch.setattr(
        scraper,
        "get_all_emails",
        lambda mailbox, folder: (
            [outlook_email] if folder == "inbox" else []
        )
    )

    result = scraper.scheduled_email_scrape()

    assert result["new_emails"] == 0
    assert scraper.load_json(emails_file) == []
