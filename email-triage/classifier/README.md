# Classifier: Keyword Rules Engine + AI Classification Model

**Author:** Abdelmoneim Elserafy (40408771)

Decides whether an email to an Advisor of Studies contains a student welfare concern that should be referred to the Student Support Officer (SSO). It combines a local AI model with an editable keyword rules engine, and explains every decision.

## How a decision is made

1. **Clean**: quoted replies and forwarded messages are removed, so only the student's own words are judged (`app/cleaner.py`).
2. **Rules engine**: editable keyword rules in `app/rules.json` give a score from 0 to 1 and list which rules matched (`app/rules_engine.py`).
3. **AI model**: a local embedding model (`all-MiniLM-L6-v2`) plus a logistic-regression head gives the probability of a concern (`app/model.py`). It runs on CPU with no internet access.
4. **Decision function** (`app/decision.py`):
   - If a **crisis rule** matched → **refer** (safety floor, overrides the model)
   - Otherwise `score = 0.7 × model probability + 0.3 × rule score`
   - `score ≥ 0.30` (`DECISION_THRESHOLD`) → **refer**, otherwise **no_refer**
   - If the model can't be loaded, the service falls back to **rules only**.

## Results (synthetic emails, model v1)

| Heldout set (18 unseen emails) | Recall | Precision | Missed | False alarms |
|---|---|---|---|---|
| Rules only | 11% | 100% | 8 | 0 |
| Model only | 100% | 75% | 0 | 3 |
| **Hybrid** | **100%** | **82%** | **0** | **2** |

All test data is synthetic (`data/synthetic_emails.json`: 42 dev, 18 heldout). No real student emails are used.

## Setup

From the repo root:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
cd email-triage\classifier
pip install -r requirements.txt
```

## Commands

Run all commands from `email-triage/classifier`.

| Task | Command |
|---|---|
| Train model v1 (downloads the embedder once to `models/`) | `python -m scripts.train_model v1` |
| Evaluate rules only | `python -m scripts.evaluate_rules heldout` |
| Evaluate model only | `python -m scripts.evaluate_model heldout v1` |
| Compare rules / model / hybrid | `python -m scripts.compare heldout v1` |
| Run the API locally | `uvicorn app.main:app --port 8000`, then open http://localhost:8000/docs |
| Run the tests (19) | `python -m pytest tests -v` |

## API

**`GET /health`** → `{"status": "ok", "mode": "hybrid" | "rules_only", "model_version": "v1"}`

**`POST /classify`**
```json
{"email_id": "abc123", "subject": "Missed lab", "body": "Sorry I missed the lab, my mum is in hospital."}
```
Response:
```json
{"email_id": "abc123", "decision": "refer", "score": 0.72, "threshold": 0.3,
 "reason": "combined_score", "model_version": "v1", "model_probability": 0.60,
 "rule_score": 1.0, "matched_rules": [{"id": "R03", "category": "family_illness", "weight": 0.6, "text": "mum is in hospital"}]}
```
`reason` is `combined_score`, `crisis_rule` or `rules_fallback`.

## SSO correction loop

The SSO fixes mistakes without a developer by adding example emails written in their own words (never real student emails).

```powershell
python -m scripts.correct add --label no_refer --by sso --note "family celebration" --subject "Friday" --body "going home for my sister's wedding"
python -m scripts.correct retrain v2 --by sso     # trains, regression-tests, promotes only if it passes
python -m scripts.correct remove C001 --by sso    # delete a bad example
python -m scripts.correct rollback v1 --by sso    # switch back to an older version
python -m scripts.correct history                 # audit trail of every change
```

A new version goes live only if, across all 60 synthetic emails:
- recall does not drop,
- false alarms do not increase, and
- every correction is learned.

The live version is stored in `models/active.txt` and every change is logged in `models/history.jsonl`.

## Docker

```powershell
docker build -t email-triage/classifier .
docker run --rm -p 8000:8000 --read-only --tmpfs /tmp -e MODEL_DIR=/models -v "${PWD}\models:/models:ro" email-triage/classifier
```
The model is **not** built into the image. It's mounted read-only at `/models`, so versions can change without a rebuild. The container needs no internet access.

## Limitations

- The synthetic dataset is small (60 emails), so results show the approach works but are not a guarantee on real email.
- E045 (gambling debt) is only just above the threshold (0.31 against 0.30).
- A single correction example has limited effect on differently-worded emails, so several examples may be needed.
- The regression gate uses the heldout emails, so after corrections they are no longer fully unseen. The headline results are from v1, before any corrections.

## Files

| File | Purpose |
|---|---|
| `app/cleaner.py` | Strip quoted/forwarded text |
| `app/rules.json`, `app/rules_engine.py` | Keyword rules and scoring |
| `app/model.py` | Embedding model + classifier head |
| `app/decision.py` | Combine model + rules into a decision |
| `app/registry.py` | Live version + change history |
| `app/main.py` | FastAPI service |
| `scripts/` | Train, evaluate, compare, SSO correction tool |
| `tests/` | Unit and API tests |
| `data/synthetic_emails.json` | Synthetic test emails |