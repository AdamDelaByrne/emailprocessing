"""
Classifier service (FastAPI).
The worker calls POST /classify for each email. Docker calls GET /health.
If the AI model can't be loaded, the service still works using the rules engine only.
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pydantic import BaseModel, Field

from app.decision import decide
from app.model import load_embedder, load_head, predict_proba, prepare_text
from app.registry import get_active_version
from app.rules_engine import load_rules, rules_decision, score_email

log = logging.getLogger("classifier")
MODEL_VERSION = get_active_version()
state = {}  # holds the loaded rules, embedder and head


# Author: Abdelmoneim Elserafy (40408771)
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load the rules and model once at startup. Fall back to rules-only if the model fails."""
    state["rules"] = load_rules()
    try:
        state["embedder"] = load_embedder()
        state["head"] = load_head(MODEL_VERSION)
        state["mode"] = "hybrid"
    except Exception as error:
        log.error("Model %s could not be loaded, using rules only: %s", MODEL_VERSION, error)
        state["mode"] = "rules_only"
    yield
    state.clear()


app = FastAPI(title="Email triage classifier", lifespan=lifespan)


# Author: Abdelmoneim Elserafy (40408771)
class ClassifyRequest(BaseModel):
    """What the worker sends."""
    email_id: str | None = None
    subject: str = Field(default="", max_length=1000)
    body: str = Field(max_length=100_000)


# Author: Abdelmoneim Elserafy (40408771)
class ClassifyResponse(BaseModel):
    """What the classifier sends back."""
    email_id: str | None
    decision: str
    score: float
    threshold: float
    reason: str
    model_version: str
    model_probability: float | None
    rule_score: float
    matched_rules: list


# Author: Abdelmoneim Elserafy (40408771)
@app.get("/health")
def health() -> dict:
    """Tell Docker the service is up, and whether the AI model is loaded."""
    return {"status": "ok", "mode": state.get("mode"), "model_version": MODEL_VERSION}


# Author: Abdelmoneim Elserafy (40408771)
@app.post("/classify", response_model=ClassifyResponse)
def classify(request: ClassifyRequest) -> ClassifyResponse:
    """Classify one email and explain the decision."""
    text = prepare_text(request.subject, request.body)
    rule_result = score_email(text, state["rules"])

    if state["mode"] == "hybrid":
        probability = predict_proba(state["embedder"], state["head"], [text])[0]
        d = decide(probability, rule_result)
        return ClassifyResponse(email_id=request.email_id, decision=d.decision, score=d.score,
                                threshold=d.threshold, reason=d.reason, model_version=MODEL_VERSION,
                                model_probability=d.model_probability, rule_score=d.rule_score,
                                matched_rules=d.matched_rules)

    # Fallback: the model isn't available, so use the rules engine on its own
    threshold = state["rules"]["threshold"]
    return ClassifyResponse(email_id=request.email_id,
                            decision=rules_decision(rule_result, threshold),
                            score=rule_result.score, threshold=threshold, reason="rules_fallback",
                            model_version=f"rules-v{state['rules']['version']}",
                            model_probability=None, rule_score=rule_result.score,
                            matched_rules=rule_result.matched)