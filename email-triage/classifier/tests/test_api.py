"""Tests for the classifier service (needs the trained model in models/)."""
import pytest
from fastapi.testclient import TestClient

import app.main as main


# Author: Abdelmoneim Elserafy (40408771)
@pytest.fixture(scope="module")
def client():
    with TestClient(main.app) as c:
        yield c


# Author: Abdelmoneim Elserafy (40408771)
def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["mode"] == "hybrid"


# Author: Abdelmoneim Elserafy (40408771)
def test_minimal_pair(client):
    """Same situation, different reason: only the welfare one should be referred."""
    mum = client.post("/classify", json={"subject": "Missed lab",
                      "body": "Sorry I missed the lab, I've been looking after my mum since she went into hospital."})
    interview = client.post("/classify", json={"subject": "Missed lab",
                            "body": "Sorry I missed the lab, I had a job interview."})
    assert mum.json()["decision"] == "refer"
    assert interview.json()["decision"] == "no_refer"


# Author: Abdelmoneim Elserafy (40408771)
def test_quoted_concern_is_ignored(client):
    """A worrying line inside a quoted earlier message must not trigger a referral."""
    body = "Thanks, see you Monday!\n\nOn Tue, Dr Smith wrote:\n> I want to end my life"
    response = client.post("/classify", json={"subject": "Re: meeting", "body": body})
    assert response.json()["reason"] != "crisis_rule"


# Author: Abdelmoneim Elserafy (40408771)
def test_missing_body_is_rejected(client):
    assert client.post("/classify", json={"subject": "no body"}).status_code == 422


# Author: Abdelmoneim Elserafy (40408771)
def test_falls_back_to_rules_when_model_missing(monkeypatch):
    monkeypatch.setattr(main, "MODEL_VERSION", "does_not_exist")
    with TestClient(main.app) as c:
        assert c.get("/health").json()["mode"] == "rules_only"
        response = c.post("/classify", json={"body": "I want to end my life"}).json()
        assert response["decision"] == "refer"
        assert response["reason"] == "rules_fallback"