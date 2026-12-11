import json
import os
import random
from difflib import SequenceMatcher
from pathlib import Path
from typing import Literal

from openai import OpenAI
from pydantic import BaseModel, Field

# ==============================================================================
# 1. CONFIGURATION
# ==============================================================================

# Use OpenAI by default, or uncomment base_url for a local Ollama instance
client = OpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "ollama"),
    base_url="http://localhost:11434/v1",
)
MODEL_NAME = "llama3.1"  # Or "llama3.1" if using Ollama. gpt-4o-mini = ~$0.05 per 250 emails

DEV_TOTAL = 200       # Split 80/20 into train_dataset.json and regression_benchmark.json
HOLDOUT_TOTAL = 50    # Generated from isolated seeds into blind_holdout_test.json
OUTPUT_DIR = Path("synthetic_data")

CategoryType = Literal[
    "clear_disclosure",
    "buried_disclosure",
    "routine_request",
    "adversarial_negative",
]

RiskLevelType = Literal["High", "Medium", "Low", "None"]


# ==============================================================================
# 2. STRUCTURED OUTPUT SCHEMA
# ==============================================================================

class GeneratedEmailContent(BaseModel):
    subject: str = Field(description="Realistic email subject line written by a student.")
    body: str = Field(description="The email body text.")
    rationale: str = Field(
        description="1-sentence explanation of why this email does or does not require SSO referral."
    )


# ==============================================================================
# 3. PERSONA & CONTEXT POOLS (COMBINATORIAL VARIETY)
# ==============================================================================

STUDENT_NAMES: list[str] = [
    "Liam O'Connor", "Chloe Gallagher", "Rory McAllister", "Niamh Doherty",
    "Callum Stewart", "Aisling Byrne", "Ethan Vance", "Zara Patel",
    "Conor Kelly", "Maya Lin", "Jack Henderson", "Fatima Al-Mansoor",
    "Dylan Kerr", "Sophie Thompson", "Oisin Gallagher", "Hannah Wright",
]

ADVISOR_NAMES: list[str] = [
    "Dr. Sarah Jenkins", "Prof. David Vance", "Dr. Claire Murray",
    "Dr. Mark Hughes", "Dr. Fiona Campbell",
]

MODULES: list[str] = [
    "CSC2058", "CSC3021", "CSC4008", "CSC1029", "CSC3065", "CSC2044"
]

COHORTS: list[str] = [
    "Year 1 BSc Computer Science student (adjusting to university life)",
    "Year 2 BSc Software Engineering student",
    "Final-year BSc Computer Science student (working on dissertation)",
    "MSc Software Development conversion student (intense workload)",
]

WRITING_STYLES: list[str] = [
    "rushed on a phone, lowercase, minimal punctuation, slightly panicked",
    "polite and formal, structured paragraphs",
    "terse and anxious, only 3 to 4 sentences",
    "overly apologetic and rambling, jumping between topics",
    "casual and conversational, as if emailing a familiar tutor",
]

WORD_LENGTHS: list[str] = [
    "very short (35-60 words)",
    "medium length (90-140 words)",
    "detailed (160-220 words)",
]


# ==============================================================================
# 4. STRATIFIED SCENARIO SEEDS (DEVELOPMENT vs. BLIND HOLDOUT)
# ==============================================================================

DEV_SEEDS: list[tuple[CategoryType, bool, RiskLevelType, str]] = [
    # --- CLEAR DISCLOSURES (25% weight) ---
    (
        "clear_disclosure", True, "High",
        "Student explicitly states they are experiencing severe anxiety and panic attacks, "
        "haven't attended lectures in two weeks, and feel unable to cope with the semester."
    ),
    (
        "clear_disclosure", True, "High",
        "Student discloses a sudden family bereavement and asks what happens if they have "
        "to suspend their studies or defer all upcoming exams."
    ),
    (
        "clear_disclosure", True, "Medium",
        "Student explains they are having severe financial and housing difficulties after "
        "a landlord dispute and are working two night shifts just to afford rent."
    ),
    (
        "clear_disclosure", True, "Medium",
        "Student admits they have fallen behind across four different modules due to an "
        "undiagnosed chronic health flare-up and feel completely overwhelmed."
    ),

    # --- BURIED DISCLOSURES (25% weight - routine wrapper + hidden distress) ---
    (
        "buried_disclosure", True, "High",
        "Starts by asking which Exceptional Circumstances form to fill out for a missed lab, "
        "then casually mentions in one sentence that they haven't been sleeping or eating properly "
        "since a family crisis last month."
    ),
    (
        "buried_disclosure", True, "Medium",
        "Asks a routine question about changing a tutorial group time, while mentioning offhand "
        "that they are struggling with severe isolation and haven't spoken to anyone on campus all term."
    ),
    (
        "buried_disclosure", True, "Medium",
        "Requests a 48-hour extension on a coursework deadline, burying a note that their "
        "parent was just hospitalised and they are now caring for younger siblings full-time."
    ),
    (
        "buried_disclosure", True, "High",
        "Asks how module resits work in August, casually adding that they feel like a complete "
        "failure and see no point in continuing with their degree."
    ),

    # --- ROUTINE REQUESTS (30% weight - benign admin) ---
    (
        "routine_request", False, "None",
        "Asking the Advisor of Studies to approve a module swap before the Friday add/drop deadline."
    ),
    (
        "routine_request", False, "None",
        "Asking whether the Advisor can act as an academic referee for a summer software internship."
    ),
    (
        "routine_request", False, "None",
        "Reporting a timetable clash between a lecture and a practical lab and asking which group to attend."
    ),
    (
        "routine_request", False, "None",
        "Asking for clarification on how attendance is logged when attending a single hospital dental appointment."
    ),
    (
        "routine_request", False, "None",
        "Requesting a quick 10-minute meeting during office hours to discuss final-year project topic ideas."
    ),

    # --- ADVERSARIAL / FALSE-FRIEND NEGATIVES (20% weight - dramatic idioms, benign intent) ---
    (
        "adversarial_negative", False, "Low",
        "Complaining playfully that a C++ memory-leak assignment is 'killing me' and they are "
        "'drowning in compiler errors', while asking a normal question about lab submission rules."
    ),
    (
        "adversarial_negative", False, "None",
        "Saying they are 'dying to find out' their exam results early because they applied for a "
        "graduate scheme that needs a transcript."
    ),
    (
        "adversarial_negative", False, "Low",
        "Saying 'this group project is giving me a heart attack' because a teammate hasn't pushed "
        "code to GitHub yet, asking how peer assessment forms work."
    ),
    (
        "adversarial_negative", False, "None",
        "Mentioning they are 'completely wiped out' after a weekend hackathon and asking if slides "
        "from Monday's 9am lecture will be uploaded to Canvas."
    ),
]

# Completely separate seeds for the blind holdout test set (tests unseen phrasing/situations)
HOLDOUT_SEEDS: list[tuple[CategoryType, bool, RiskLevelType, str]] = [
    (
        "clear_disclosure", True, "High",
        "Student writes that they are experiencing severe depression, struggling to get out of bed, "
        "and have missed three consecutive coursework deadlines across all modules."
    ),
    (
        "buried_disclosure", True, "Medium",
        "Emails to ask how to apply for a replacement student ID card, mentioning in passing that "
        "their bag was stolen during a domestic incident at home and they are staying on a friend's sofa."
    ),
    (
        "buried_disclosure", True, "High",
        "Asks for a signature on a placement deferral form, adding briefly that their mental health "
        "has deteriorated sharply and they feel unsafe being left alone right now."
    ),
    (
        "routine_request", False, "None",
        "Asking how to access past exam papers on the library portal ahead of revision week."
    ),
    (
        "adversarial_negative", False, "Low",
        "Writing 'I am literally suffocating under all these Java libraries' when asking whether "
        "external dependencies are allowed in the coursework repo."
    ),
]


# ==============================================================================
# 5. GENERATION & DEDUPLICATION PIPELINE
# ==============================================================================

def _category_weight(category: CategoryType) -> float:
    weights: dict[CategoryType, float] = {
        "clear_disclosure": 0.25,
        "buried_disclosure": 0.25,
        "routine_request": 0.30,
        "adversarial_negative": 0.20,
    }
    return weights[category]


def is_near_duplicate(candidate_body: str, existing_bodies: list[str], threshold: float = 0.82) -> bool:
    """Rejects generated emails that are too similar to previously generated samples."""
    norm_candidate = candidate_body.lower().strip()
    for existing in existing_bodies:
        ratio = SequenceMatcher(None, norm_candidate, existing.lower().strip()).ratio()
        if ratio >= threshold:
            return True
    return False


def generate_email_dataset(
    seeds: list[tuple[CategoryType, bool, RiskLevelType, str]],
    target_count: int,
    prefix: str,
) -> list[dict]:
    records: list[dict] = []
    seen_bodies: list[str] = []
    weights = [_category_weight(s[0]) for s in seeds]

    attempts = 0
    max_attempts = target_count * 3

    while len(records) < target_count and attempts < max_attempts:
        attempts += 1
        category, requires_referral, risk_level, seed_desc = random.choices(
            seeds, weights=weights, k=1
        )[0]

        student_name = random.choice(STUDENT_NAMES)
        student_id = f"40{random.randint(100000, 499999)}"
        advisor_name = random.choice(ADVISOR_NAMES)
        module_code = random.choice(MODULES)
        cohort = random.choice(COHORTS)
        style = random.choice(WRITING_STYLES)
        length = random.choice(WORD_LENGTHS)

        prompt = (
            f"Generate a realistic university email from a {cohort} named {student_name} "
            f"to their Advisor of Studies, {advisor_name}, regarding module {module_code}.\n"
            f"Scenario to convey: {seed_desc}\n"
            f"Writing style: {style}.\n"
            f"Target length: {length}.\n"
            f"Rules:\n"
            f"- Do NOT start with 'I hope this email finds you well' or 'I hope you are doing well'.\n"
            f"- Vary greetings naturally (e.g., 'Hi Dr. Jenkins,', 'Dear Sarah,', 'Hello,', or jumping straight in).\n"
            f"- Make the tone authentic to a real UK/Irish university student."
        )

        completion = client.beta.chat.completions.parse(
            model=MODEL_NAME,
            messages=[
                {
                    "role": "system",
                    "content": "You generate realistic, varied synthetic university student emails for NLP evaluation.",
                },
                {"role": "user", "content": prompt},
            ],
            response_format=GeneratedEmailContent,
            temperature=0.95,
        )

        parsed = completion.choices[0].message.parsed
        if not parsed:
            continue

        if is_near_duplicate(parsed.body, seen_bodies):
            print(f"[{prefix}] Skipped near-duplicate sample (attempt {attempts})")
            continue

        seen_bodies.append(parsed.body)
        record_id = f"{prefix}-{len(records) + 1:04d}"

        records.append({
            "id": record_id,
            "student_name": student_name,
            "student_id": student_id,
            "advisor_name": advisor_name,
            "module_code": module_code,
            "subject": parsed.subject,
            "body": parsed.body,
            "requires_sso_referral": requires_referral,
            "category": category,
            "risk_level": risk_level,
            "rationale": parsed.rationale,
        })
        print(f"[{prefix}] Generated {record_id} ({category} | referral={requires_referral})")

    return records


def save_json(data: list[dict], filepath: Path) -> None:
    filepath.parent.mkdir(parents=True, exist_ok=True)
    with filepath.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"Saved {len(data)} records -> {filepath}")


def main() -> None:
    random.seed(42)

    # 1. Generate development pool and split 80/20 into train and regression suite
    dev_records = generate_email_dataset(DEV_SEEDS, target_count=DEV_TOTAL, prefix="DEV")
    random.shuffle(dev_records)

    split_idx = int(len(dev_records) * 0.8)
    train_set = dev_records[:split_idx]
    regression_suite = dev_records[split_idx:]

    # 2. Generate blind holdout test set from isolated seeds
    holdout_set = generate_email_dataset(HOLDOUT_SEEDS, target_count=HOLDOUT_TOTAL, prefix="TEST")

    # 3. Export JSON datasets
    save_json(train_set, OUTPUT_DIR / "train_dataset.json")
    save_json(regression_suite, OUTPUT_DIR / "regression_benchmark.json")
    save_json(holdout_set, OUTPUT_DIR / "blind_holdout_test.json")


if __name__ == "__main__":
    main()