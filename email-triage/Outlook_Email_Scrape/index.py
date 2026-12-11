#Harry Duncan - 40402546
#Harry Duncan was responsilbe for coding this entire file 
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException

from pydantic import BaseModel



class ProcessedEmails(BaseModel):
    ids: list[str]

app = FastAPI(title="Student Support Email Queue API")

# File location
BASE_DIR = Path(__file__).resolve().parent
EMAILS_FILE = BASE_DIR / "exports" / "emails.json"
QUEUE_FILE = BASE_DIR / "exports" / "email_queue.json"


@app.get("/")#Harry Duncan - 40402546
def home():#Harry Duncan - 40402546
    return {
        "message": "Email Queue API is running"
    }


@app.get("/queue")#Harry Duncan - 40402546
def get_email_queue():#Harry Duncan - 40402546
    """Return all emails currently waiting in the queue."""

    if not QUEUE_FILE.exists():
        raise HTTPException(
            status_code=404,
            detail="Email queue file does not exist."
        )

    try:
        with QUEUE_FILE.open("r", encoding="utf-8") as file:
            emails = json.load(file)

        if not isinstance(emails, list):
            raise HTTPException(
                status_code=500,
                detail="Email queue must contain a JSON list."
            )

        return {
            "total_emails": len(emails),
            "emails": emails
        }

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=503,
            detail="Email queue is currently being updated. Try again."
        )

    except OSError as error:
        raise HTTPException(
            status_code=500,
            detail=f"Could not read email queue: {error}"
        )

@app.post("/queue/processed")#Harry Duncan - 40402546
def mark_emails_processed(request: ProcessedEmails):#Harry Duncan - 40402546

    if not EMAILS_FILE.exists():
        raise HTTPException(status_code=404, detail="Emails file not found.")

    try:
        with EMAILS_FILE.open("r", encoding="utf-8") as file:
            emails = json.load(file)

        processed_ids = set(request.ids)
        updated_count = 0

        for email in emails:
            if email.get("id") in processed_ids:
                email["ai_has_read"] = True
                updated_count += 1

        # Update master emails file
        with EMAILS_FILE.open("w", encoding="utf-8") as file:
            json.dump(emails, file, indent=4, ensure_ascii=False)

        # Rebuild queue from remaining unread emails
        pending_emails = [
            email for email in emails
            if email.get("ai_has_read") is False
        ]

        with QUEUE_FILE.open("w", encoding="utf-8") as file:
            json.dump(pending_emails, file, indent=4, ensure_ascii=False)

        return {
            "message": "Emails marked as processed.",
            "updated": updated_count,
            "remaining_in_queue": len(pending_emails)
        }

    except (json.JSONDecodeError, OSError) as error:
        raise HTTPException(status_code=500, detail=str(error))