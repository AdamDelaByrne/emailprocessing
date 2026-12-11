#Harry Duncan - 40402546
#Harry Duncan was responsilbe for coding this entire file
import json
import pytest

from queue_handler import remove_personal_details, update_email_queue


def test_remove_personal_details_from_processed_email():#Harry Duncan - 40402546
    emails = [
        {
            "id": "123",
            "subject": "Student support",
            "body": "Help required",
            "student_id": "12345678",
            "ai_has_read": True
        }
    ]

    result = remove_personal_details(emails)

    assert result[0]["id"] == "123"
    assert result[0]["ai_has_read"] is True
    assert "subject" not in result[0]
    assert "body" not in result[0]
    assert "student_id" not in result[0]


def test_unprocessed_email_keeps_personal_details():#Harry Duncan - 40402546
    emails = [
        {
            "id": "456",
            "subject": "Student enquiry",
            "body": "I need help",
            "student_id": "87654321",
            "ai_has_read": False
        }
    ]

    result = remove_personal_details(emails)

    assert result[0]["subject"] == "Student enquiry"
    assert result[0]["body"] == "I need help"
    assert result[0]["student_id"] == "87654321"


def test_update_email_queue(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails = [
        {
            "id": "123",
            "subject": "Processed email",
            "body": "Personal information",
            "ai_has_read": True
        },
        {
            "id": "456",
            "subject": "Pending email",
            "body": "Still needs processing",
            "ai_has_read": False
        }
    ]

    emails_file.write_text(json.dumps(emails), encoding="utf-8")

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    saved_emails = json.loads(emails_file.read_text(encoding="utf-8"))
    queue = json.loads(queue_file.read_text(encoding="utf-8"))

    assert "subject" not in saved_emails[0]
    assert "body" not in saved_emails[0]

    assert len(queue) == 1
    assert queue[0]["id"] == "456"
    assert queue[0]["subject"] == "Pending email"


def test_empty_emails_file_creates_empty_queue(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails_file.write_text("[]", encoding="utf-8")

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    queue = json.loads(queue_file.read_text(encoding="utf-8"))

    assert queue == []


def test_missing_emails_file_does_not_crash(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    assert not queue_file.exists()


def test_invalid_json_is_handled(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails_file.write_text("{invalid json}", encoding="utf-8")

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    assert not queue_file.exists()


def test_multiple_processed_emails_are_redacted():#Harry Duncan - 40402546
    emails = [
        {
            "id": "123",
            "subject": "First email",
            "body": "First body",
            "student_id": "11111111",
            "ai_has_read": True
        },
        {
            "id": "456",
            "subject": "Second email",
            "body": "Second body",
            "student_id": "22222222",
            "ai_has_read": True
        }
    ]

    result = remove_personal_details(emails)

    for email in result:
        assert "id" in email
        assert email["ai_has_read"] is True
        assert "subject" not in email
        assert "body" not in email
        assert "student_id" not in email


def test_mixed_emails_only_redact_processed_emails():#Harry Duncan - 40402546
    emails = [
        {
            "id": "123",
            "subject": "Processed email",
            "body": "Processed body",
            "student_id": "11111111",
            "ai_has_read": True
        },
        {
            "id": "456",
            "subject": "Pending email",
            "body": "Pending body",
            "student_id": "22222222",
            "ai_has_read": False
        }
    ]

    result = remove_personal_details(emails)

    # Processed email should have personal details removed
    assert "subject" not in result[0]
    assert "body" not in result[0]
    assert "student_id" not in result[0]

    # Pending email should retain personal details
    assert result[1]["subject"] == "Pending email"
    assert result[1]["body"] == "Pending body"
    assert result[1]["student_id"] == "22222222"


def test_email_without_ai_flag_is_not_added_to_queue(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails = [
        {
            "id": "123",
            "subject": "Missing flag"
        }
    ]

    emails_file.write_text(json.dumps(emails), encoding="utf-8")

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    queue = json.loads(queue_file.read_text(encoding="utf-8"))

    assert queue == []


def test_none_ai_flag_is_not_added_to_queue(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails = [
        {
            "id": "123",
            "subject": "Invalid flag",
            "ai_has_read": None
        }
    ]

    emails_file.write_text(json.dumps(emails), encoding="utf-8")

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    queue = json.loads(queue_file.read_text(encoding="utf-8"))

    assert queue == []


def test_unexpected_json_structure_is_rejected(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails_file.write_text(
        json.dumps({"id": "123", "ai_has_read": False}),
        encoding="utf-8"
    )

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    assert not queue_file.exists()


def test_all_sensitive_fields_are_removed():#Harry Duncan - 40402546
    sensitive_fields = [
        "body",
        "subject",
        "student_id",
        "student_name",
        "advisor_name",
        "advisor_email",
        "module_code",
    ]

    email = {
        "id": "123",
        "ai_has_read": True,
        **{field: "personal information" for field in sensitive_fields}
    }

    result = remove_personal_details([email])

    for field in sensitive_fields:
        assert field not in result[0]

    assert result[0]["id"] == "123"
    assert result[0]["ai_has_read"] is True


def test_queue_overwrites_old_entries(tmp_path, monkeypatch):#Harry Duncan - 40402546
    emails_file = tmp_path / "emails.json"
    queue_file = tmp_path / "email_queue.json"

    emails = [
        {
            "id": "456",
            "subject": "New pending email",
            "ai_has_read": False
        }
    ]

    emails_file.write_text(json.dumps(emails), encoding="utf-8")

    # Add an old entry to the queue
    queue_file.write_text(
        json.dumps([{"id": "old-email"}]),
        encoding="utf-8"
    )

    monkeypatch.setattr("queue_handler.EMAILS_FILE", emails_file)
    monkeypatch.setattr("queue_handler.QUEUE_FILE", queue_file)

    update_email_queue()

    queue = json.loads(queue_file.read_text(encoding="utf-8"))

    assert len(queue) == 1
    assert queue[0]["id"] == "456"
    assert queue[0]["id"] != "old-email"
