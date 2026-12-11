#Harry Duncan - 40402546
#Harry Duncan was resposnsible for this entire file
import json
import json

from fastapi.testclient import TestClient

import scrapetest as scraper
import queue_handler
import index as queue_api


def test_email_scraping_queue_and_processing(tmp_path, monkeypatch):#Harry Duncan - 40402546
    # Use temporary files so the real email data is untouched.
    emails_file = tmp_path / "emails.json"
    processed_file = tmp_path / "processed_email_ids.json"
    queue_file = tmp_path / "email_queue.json"

    emails_file.write_text("[]", encoding="utf-8")
    processed_file.write_text("[]", encoding="utf-8")

    # Give all three components the same test files.
    monkeypatch.setattr(scraper, "EMAIL_FILE", emails_file)
    monkeypatch.setattr(scraper, "PROCESSED_FILE", processed_file)

    monkeypatch.setattr(queue_handler, "EMAILS_FILE", emails_file)
    monkeypatch.setattr(queue_handler, "QUEUE_FILE", queue_file)

    monkeypatch.setattr(queue_api, "EMAILS_FILE", emails_file)
    monkeypatch.setattr(queue_api, "QUEUE_FILE", queue_file)

    # Configure the scraper for testing.
    monkeypatch.setattr(scraper, "AUTH_MODE", "delegated")
    monkeypatch.setattr(
        scraper,
        "ADVISOR_MAILBOXES",
        {"advisor@qub.ac.uk": "Test Advisor"}
    )
    monkeypatch.setattr(scraper, "ENFORCE_SENDER_DOMAIN_FILTER", True)
    monkeypatch.setattr(
        scraper,
        "ALLOWED_EMAIL_DOMAINS",
        {"qub.ac.uk"}
    )
    monkeypatch.setattr(
        scraper,
        "validate_delegated_mailbox",
        lambda: None
    )

    # Simulate an email retrieved from Outlook.
    outlook_email = {
        "id": "test-email-001",
        "from": {
            "emailAddress": {
                "name": "Test Student",
                "address": "student@qub.ac.uk"
            }
        },
        "toRecipients": [],
        "subject": "Help with CSC2044",
        "body": {
            "contentType": "text",
            "content": "My student ID is 40271670."
        }
    }

    monkeypatch.setattr(
        scraper,
        "get_all_emails",
        lambda mailbox, folder:
            [outlook_email] if folder == "inbox" else []
    )

    # STEP 1: Scrape the email.
    scrape_result = scraper.scheduled_email_scrape()

    assert scrape_result["new_emails"] == 1

    saved_emails = json.loads(emails_file.read_text(encoding="utf-8"))
    assert len(saved_emails) == 1

    email_id = saved_emails[0]["id"]

    # STEP 2: Build the AI processing queue.
    queue_handler.update_email_queue()

    queued_emails = json.loads(queue_file.read_text(encoding="utf-8"))
    assert len(queued_emails) == 1
    assert queued_emails[0]["id"] == email_id

    # STEP 3: Retrieve the queue through the API.
    client = TestClient(queue_api.app)

    response = client.get("/queue")

    assert response.status_code == 200
    assert response.json()["total_emails"] == 1

    # STEP 4: Simulate the classifier marking the email processed.
    response = client.post(
        "/queue/processed",
        json={"ids": [email_id]}
    )

    assert response.status_code == 200
    assert response.json()["updated"] == 1

    # STEP 5: Run the queue handler again to redact personal data.
    queue_handler.update_email_queue()

    final_emails = json.loads(emails_file.read_text(encoding="utf-8"))
    final_queue = json.loads(queue_file.read_text(encoding="utf-8"))

    assert final_emails[0]["ai_has_read"] is True
    assert "student_id" not in final_emails[0]
    assert "subject" not in final_emails[0]
    assert final_queue == []
