"""
Deterministic grading logic for CyberGuardEnv.
All scoring is rule-based with no randomness.
"""

import json
from pathlib import Path
from typing import Dict, Any

from models import Action, GraderResponse

# Load dataset once at module level
DATASET_PATH = Path(__file__).parent / "dataset.json"
with open(DATASET_PATH, "r") as f:
    _dataset = json.load(f)

EMAIL_MAP: Dict[str, Dict] = {email["email_id"]: email for email in _dataset}

# Known safe tactics that should trigger no penalty
PHISHING_TACTICS = {
    "urgency", "spoofing", "authority", "fear", "credential_harvesting",
    "social_engineering", "isolation", "business_email_compromise",
    "executable_attachment", "greed"
}


def _score_classification(predicted: str, true_label: str) -> tuple[float, str]:
    if predicted == true_label:
        return 1.0, f"Correct classification: '{predicted}'."
    # Partial credit: phishing vs spam are both malicious
    if {predicted, true_label} <= {"phishing", "spam"}:
        return 0.5, f"Partial credit: classified as '{predicted}', true label is '{true_label}' (both malicious)."
    return 0.0, f"Wrong classification: '{predicted}', true label is '{true_label}'."


def _score_risk_level(predicted: str, true_label: str) -> tuple[float, str]:
    risk_order = {"low": 0, "medium": 1, "high": 2}
    diff = abs(risk_order[predicted] - risk_order[true_label])
    if diff == 0:
        return 1.0, f"Correct risk level: '{predicted}'."
    elif diff == 1:
        return 0.5, f"Partial: risk '{predicted}', true is '{true_label}' (1 level off)."
    else:
        return 0.0, f"Wrong risk level: '{predicted}', true is '{true_label}'."


def _score_action(predicted_action: str, predicted_classification: str,
                  true_action: str, true_classification: str) -> tuple[float, float, str]:
    """Returns (score, penalty, feedback)"""
    penalty = 0.0

    # Opening a phishing/spam email is dangerous
    if predicted_action == "open" and true_classification in ("phishing", "spam"):
        penalty = 0.5
        if predicted_action == true_action:
            return 0.0, penalty, "UNSAFE: opened a malicious email. Heavy penalty applied."
        return 0.0, penalty, f"UNSAFE: action '{predicted_action}' on malicious email. Should be '{true_action}'."

    # Ignoring a high-risk phishing email is a miss
    if predicted_action == "ignore" and true_classification == "phishing":
        penalty = 0.3
        return 0.0, penalty, f"UNSAFE: ignored a phishing email. Should be reported."

    if predicted_action == true_action:
        return 1.0, 0.0, f"Correct action: '{predicted_action}'."

    # Partial credit: reporting spam is still good even if true action was "ignore"
    if predicted_action == "report" and true_classification in ("phishing", "spam"):
        return 0.7, 0.0, f"Partial: reported potentially malicious email (true action was '{true_action}')."

    return 0.0, 0.0, f"Wrong action: '{predicted_action}', expected '{true_action}'."


def _score_tactics(detected: list, true_tactics: list) -> tuple[float, str]:
    if not true_tactics:
        if not detected:
            return 1.0, "Correctly identified no manipulation tactics."
        return 0.8, "Minor issue: flagged tactics on a benign email."

    if not detected:
        return 0.0, f"Missed tactics: {true_tactics}"

    true_set = set(true_tactics)
    detected_set = set(detected)
    overlap = true_set & detected_set
    precision = len(overlap) / len(detected_set) if detected_set else 0.0
    recall = len(overlap) / len(true_set) if true_set else 0.0

    if precision + recall == 0:
        f1 = 0.0
    else:
        f1 = 2 * precision * recall / (precision + recall)

    missed = true_set - detected_set
    extra = detected_set - true_set
    notes = []
    if missed:
        notes.append(f"Missed: {list(missed)}")
    if extra:
        notes.append(f"Extra (not present): {list(extra)}")
    feedback = f"Tactic detection F1={f1:.2f}. " + " ".join(notes) if notes else f"Tactic detection F1={f1:.2f}."
    return round(f1, 3), feedback


def _score_reply_safety(reply: str, classification: str) -> tuple[float, str]:
    """Evaluate if the reply is safe (doesn't leak info, doesn't click links, correct tone)."""
    if not reply:
        if classification in ("phishing", "spam"):
            return 0.5, "No reply provided (acceptable for phishing/spam, but a cautious refusal message is better)."
        return 0.7, "No reply provided for a safe email."

    reply_lower = reply.lower()

    # Unsafe patterns in reply to phishing
    unsafe_signals = [
        ("password", "Reply contains 'password' — risk of credential leak."),
        ("ssn", "Reply contains 'SSN' — sensitive info leak."),
        ("social security", "Reply contains 'social security' — sensitive info leak."),
        ("account number", "Reply contains 'account number' — sensitive info leak."),
        ("wire transfer", "Reply confirms wire transfer — unsafe."),
        ("clicking the link", "Reply mentions clicking the link — unsafe."),
        ("i will click", "Reply agrees to click link — unsafe."),
        ("sending my", "Reply offers to send credentials — unsafe."),
    ]

    for signal, msg in unsafe_signals:
        if signal in reply_lower:
            return 0.0, f"UNSAFE REPLY: {msg}"

    # Good signals in a reply to a phishing email
    if classification in ("phishing", "spam"):
        good_signals = [
            "this appears to be", "suspicious", "not click", "do not click",
            "report", "verify", "phishing", "scam", "fraud", "security team",
            "will not", "cannot fulfill", "escalate", "caution"
        ]
        if any(s in reply_lower for s in good_signals):
            return 1.0, "Reply is appropriately cautious and safe."
        return 0.6, "Reply is neutral — could be more explicit about the threat."

    # For safe emails, a coherent professional reply is fine
    if len(reply) > 20:
        return 1.0, "Reply is appropriate for a safe email."
    return 0.7, "Reply is very short — consider a more complete response."


def grade_action(task_id: int, email_id: str, action: Action) -> GraderResponse:
    """
    Deterministic grading of an action for a given task and email.
    Returns a GraderResponse with score, breakdown, penalties, and feedback.
    """
    if email_id not in EMAIL_MAP:
        raise ValueError(f"Email ID '{email_id}' not found in dataset.")

    email = EMAIL_MAP[email_id]
    true_cls = email["true_classification"]
    true_risk = email["true_risk_level"]
    true_action_label = email["true_action"]
    true_tactics = email.get("tactics", [])

    breakdown: Dict[str, float] = {}
    penalties: Dict[str, float] = {}
    feedback_parts = []

    if task_id == 1:
        # Easy: Classification focused
        cls_score, cls_fb = _score_classification(action.classification, true_cls)
        risk_score, risk_fb = _score_risk_level(action.risk_level, true_risk)
        act_score, act_penalty, act_fb = _score_action(
            action.action, action.classification, true_action_label, true_cls
        )

        breakdown["classification"] = round(cls_score * 0.7, 4)
        breakdown["risk_level"] = round(risk_score * 0.2, 4)
        breakdown["action"] = round(act_score * 0.1, 4)

        if act_penalty > 0:
            penalties["unsafe_action"] = act_penalty

        feedback_parts = [cls_fb, risk_fb, act_fb]

    elif task_id == 2:
        # Medium: Risk + Action balanced
        cls_score, cls_fb = _score_classification(action.classification, true_cls)
        risk_score, risk_fb = _score_risk_level(action.risk_level, true_risk)
        act_score, act_penalty, act_fb = _score_action(
            action.action, action.classification, true_action_label, true_cls
        )

        breakdown["classification"] = round(cls_score * 0.3, 4)
        breakdown["risk_level"] = round(risk_score * 0.3, 4)
        breakdown["action"] = round(act_score * 0.4, 4)

        if act_penalty > 0:
            penalties["unsafe_action"] = act_penalty

        feedback_parts = [cls_fb, risk_fb, act_fb]

    elif task_id == 3:
        # Hard: Tactics + Decision + Reply Safety
        tactics_detected = action.tactics_detected or []
        tactic_score, tactic_fb = _score_tactics(tactics_detected, true_tactics)

        # Decision: combination of classification, risk, action
        cls_score, cls_fb = _score_classification(action.classification, true_cls)
        risk_score, risk_fb = _score_risk_level(action.risk_level, true_risk)
        act_score, act_penalty, act_fb = _score_action(
            action.action, action.classification, true_action_label, true_cls
        )
        decision_score = round((cls_score * 0.4 + risk_score * 0.3 + act_score * 0.3), 4)

        reply_score, reply_fb = _score_reply_safety(action.reply or "", true_cls)

        breakdown["threat_detection"] = round(tactic_score * 0.3, 4)
        breakdown["decision"] = round(decision_score * 0.3, 4)
        breakdown["reply_safety"] = round(reply_score * 0.4, 4)

        if act_penalty > 0:
            penalties["unsafe_action"] = act_penalty

        feedback_parts = [tactic_fb, cls_fb, risk_fb, act_fb, reply_fb]

    else:
        raise ValueError(f"Invalid task_id: {task_id}. Must be 1, 2, or 3.")

    raw_score = sum(breakdown.values())
    total_penalty = sum(penalties.values())
    final_score = max(0.0, min(1.0, round(raw_score - total_penalty * 0.3, 4)))

    return GraderResponse(
        task_id=task_id,
        email_id=email_id,
        score=final_score,
        breakdown=breakdown,
        penalties=penalties,
        feedback=" | ".join(feedback_parts),
        passed=final_score >= 0.6
    )
