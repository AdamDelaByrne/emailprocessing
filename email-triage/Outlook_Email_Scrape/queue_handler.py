#Harry Duncan - 40402546
#Harry Duncan was resposnsible for this entire file
import json
from pathlib import Path
import time
import os
from apscheduler.schedulers.background import BackgroundScheduler

print("Process ID:", os.getpid())

BASE_DIR = Path(__file__).resolve().parent
EMAILS_FILE = BASE_DIR / "exports" / "emails.json"
QUEUE_FILE = BASE_DIR / "exports" / "email_queue.json"

def remove_personal_details(emails):#Harry Duncan - 40402546
    sensitive_fields = [
        "body",
        "subject",
        "student_id",
        "student_name",
        "advisor_name",
        "advisor_email",
        "module_code",
    ]

    for email in emails:
        if email.get("ai_has_read") is True:
            for field in sensitive_fields:
                email.pop(field, None)

    return emails



def update_email_queue():#Harry Duncan - 40402546
    if not EMAILS_FILE.exists():
        print(f"Error: {EMAILS_FILE} does not exist.")
        return

    try:
        with EMAILS_FILE.open("r", encoding="utf-8") as file:
            emails = json.load(file)

        if not isinstance(emails, list):
            print("Error: emails.json must contain a JSON list.")
            return

        # Remove personal details from emails already processed by AI
        emails = remove_personal_details(emails)

        # Save the redacted emails back to emails.json
        with EMAILS_FILE.open("w", encoding="utf-8") as file:
            json.dump(emails, file, indent=4, ensure_ascii=False)

        # Build the queue using only emails not yet processed
        pending_emails = [
            email for email in emails if email.get("ai_has_read") is False
        ]

        with QUEUE_FILE.open("w", encoding="utf-8") as file:
            json.dump(pending_emails, file, indent=4, ensure_ascii=False)

        print(f"Queue updated. {len(pending_emails)} emails awaiting AI processing.")

    except (json.JSONDecodeError, OSError) as error:
        print(f"Queue update failed: {error}")



if __name__ == "__main__":#Harry Duncan - 40402546
    scheduler = BackgroundScheduler()

    print("Email queue handler starting. First check in 10 seconds...")
    time.sleep(10)

    update_email_queue()

    scheduler.add_job(
        update_email_queue,
        trigger="interval",
        minutes=5,
        id="email_queue_update",
        max_instances=1,
        coalesce=True,
    )

    scheduler.start()
    print("Email queue scheduler started. Press Ctrl+C to stop.")

    try:
        while True:
            time.sleep(1)
    except (KeyboardInterrupt, SystemExit):
        print("\nStopping scheduler...")
        scheduler.shutdown(wait=False)
        print("Stopped.")
