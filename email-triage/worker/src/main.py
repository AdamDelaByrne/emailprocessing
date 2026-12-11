"""
Worker: connects the email queue to the classifier.
Gets pending emails from the queue API, classifies each one,
saves the result, then tells the queue which emails are done.
"""
import os
import time

import httpx

QUEUE_URL = os.getenv("QUEUE_URL", "http://localhost:8001")
CLASSIFIER_URL = os.getenv("CLASSIFIER_URL", "http://localhost:8000")
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "30"))


# Author: Abdelmoneim Elserafy (40408771)
def fetch_queue(client: httpx.Client) -> list:
    """Get the emails waiting in the queue."""
    response = client.get(f"{QUEUE_URL}/queue")
    response.raise_for_status()
    return response.json()["emails"]


# Author: Abdelmoneim Elserafy (40408771)
def classify(client: httpx.Client, email: dict) -> dict:
    """Send one email to the classifier and return its decision."""
    response = client.post(f"{CLASSIFIER_URL}/classify", json={
        "email_id": email["id"],
        "subject": email.get("subject") or "",
        "body": email.get("body") or "",
    })
    response.raise_for_status()
    return response.json()


# Author: Abdelmoneim Elserafy (40408771)
def save_result(result: dict) -> None:
    """Store the decision. Printed for now; the database comes in the next step."""
    print(f"{result['email_id']}: {result['decision']} "
          f"(score {result['score']:.2f}, {result['reason']})")


# Author: Abdelmoneim Elserafy (40408771)
def acknowledge(client: httpx.Client, ids: list) -> None:
    """Tell the queue these emails are done, so they are not sent again."""
    response = client.post(f"{QUEUE_URL}/queue/processed", json={"ids": ids})
    response.raise_for_status()


# Author: Abdelmoneim Elserafy (40408771)
def run_once(client: httpx.Client) -> None:
    """One pass: fetch, classify, save, acknowledge. Failed emails stay in the queue."""
    done = []
    for email in fetch_queue(client):
        try:
            result = classify(client, email)
            save_result(result)
            done.append(email["id"])
        except Exception as error:
            print(f"{email.get('id')}: failed, will retry next time ({error})")
    if done:
        acknowledge(client, done)


# Author: Abdelmoneim Elserafy (40408771)
def main() -> None:
    """Check the queue forever, every POLL_SECONDS."""
    print(f"Worker started. Queue: {QUEUE_URL}  Classifier: {CLASSIFIER_URL}")
    with httpx.Client(timeout=30) as client:
        while True:
            try:
                run_once(client)
            except httpx.HTTPError as error:
                print(f"Queue unavailable, retrying later ({error})")
            time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Worker stopped.")