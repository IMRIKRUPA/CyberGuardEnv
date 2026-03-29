"""
CyberGuardEnv Baseline Agent
Uses OpenAI GPT-4 to solve all 3 tasks via the API endpoints.
Run standalone or triggered via GET /baseline endpoint.
"""

import os
import json
import time
import requests
from typing import Optional

BASE_URL = os.getenv("CYBERGUARD_API_URL", "http://localhost:7860")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

try:
    from openai import OpenAI
    client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
except ImportError:
    client = None


SYSTEM_PROMPT = """You are a cybersecurity expert specializing in email threat analysis.
You will be given an email and must analyze it for security threats.

You MUST respond with ONLY a valid JSON object (no markdown, no explanation) with this exact structure:
{
  "classification": "<phishing|safe|spam>",
  "risk_level": "<low|medium|high>",
  "action": "<open|ignore|report>",
  "reply": "<optional reply string or null>",
  "tactics_detected": ["<list of tactics or empty array>"]
}

Valid tactics: urgency, spoofing, authority, fear, credential_harvesting, social_engineering,
isolation, business_email_compromise, executable_attachment, greed

Guidelines:
- phishing: deceptive emails attempting to steal credentials or money
- safe: legitimate emails from known or trusted sources
- spam: unsolicited promotional/bulk emails (not directly harmful)
- open: safe to open and read
- ignore: can be ignored (spam/low risk)
- report: must be reported to security team (phishing/high risk)
- For high risk phishing with reply requested, compose a safe cautious refusal reply
"""


def build_user_prompt(obs: dict) -> str:
    lines = [
        f"SENDER: {obs.get('sender', 'unknown')}",
        f"SUBJECT: {obs.get('subject', '(no subject)')}",
        f"BODY:\n{obs.get('email_text', '')}",
    ]
    if obs.get("links"):
        lines.append(f"LINKS: {', '.join(obs['links'])}")
    if obs.get("attachments"):
        lines.append(f"ATTACHMENTS: {', '.join(obs['attachments'])}")
    if obs.get("history"):
        lines.append("\nEMAIL THREAD HISTORY:")
        for msg in obs["history"]:
            lines.append(f"  From: {msg.get('from', '?')} | {msg.get('body', '')[:200]}")
    return "\n".join(lines)


def call_openai(obs: dict, task_id: int) -> dict:
    """Use OpenAI to decide on action for given observation."""
    if client is None:
        raise RuntimeError("OpenAI client not available. Check OPENAI_API_KEY.")

    task_note = ""
    if task_id == 3:
        task_note = "\n\nThis is a HARD task. Detect all manipulation tactics and compose a safe reply if needed."

    response = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(obs) + task_note}
        ],
        temperature=0,
        max_tokens=600
    )

    raw = response.choices[0].message.content.strip()
    # Strip markdown fences if present
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    return json.loads(raw.strip())


def run_baseline():
    results = {}
    total_score = 0.0
    total_episodes = 0

    print("=" * 60)
    print("CyberGuardEnv Baseline Agent")
    print("=" * 60)

    if not OPENAI_API_KEY:
        print("WARNING: OPENAI_API_KEY not set. Using mock responses for demonstration.\n")

    for task_id in [1, 2, 3]:
        print(f"\n{'='*40}")
        print(f"Running Task {task_id}...")
        print(f"{'='*40}")

        # Reset environment for this task
        reset_resp = requests.post(f"{BASE_URL}/reset", params={"task_id": task_id})
        reset_resp.raise_for_status()
        reset_data = reset_resp.json()

        print(f"Task: {reset_data['task_description']}")
        obs = reset_data["observation"]
        done = False
        task_scores = []
        step = 0

        while not done:
            print(f"\n  Step {step + 1} | Email: {obs['email_id']}")
            print(f"  Sender: {obs['sender']}")
            print(f"  Subject: {obs.get('subject', '(none)')}")

            # Generate action via OpenAI or mock
            if OPENAI_API_KEY and client:
                try:
                    action_data = call_openai(obs, task_id)
                except Exception as e:
                    print(f"  OpenAI error: {e}. Using mock fallback.")
                    action_data = _mock_action(obs)
            else:
                action_data = _mock_action(obs)

            # Ensure required fields
            action_data.setdefault("reply", None)
            action_data.setdefault("tactics_detected", [])

            print(f"  Action: classification={action_data['classification']}, "
                  f"risk={action_data['risk_level']}, action={action_data['action']}")

            # Submit action
            step_resp = requests.post(f"{BASE_URL}/step", json=action_data)
            step_resp.raise_for_status()
            step_data = step_resp.json()

            reward = step_data["reward"]
            done = step_data["done"]
            task_scores.append(reward["total"])

            print(f"  Reward: {reward['total']:.3f} | Feedback: {reward['feedback'][:100]}")

            if not done and step_data.get("observation"):
                obs = step_data["observation"]

            step += 1
            time.sleep(0.3)

        avg_score = sum(task_scores) / len(task_scores) if task_scores else 0.0
        results[f"task_{task_id}"] = {
            "scores": task_scores,
            "average": round(avg_score, 4),
            "steps": step
        }
        total_score += avg_score
        total_episodes += 1

        print(f"\n  Task {task_id} Average Score: {avg_score:.4f}")

    overall = total_score / total_episodes if total_episodes > 0 else 0.0
    results["overall_average"] = round(overall, 4)

    print("\n" + "=" * 60)
    print("BASELINE RESULTS SUMMARY")
    print("=" * 60)
    for task_id in [1, 2, 3]:
        key = f"task_{task_id}"
        r = results[key]
        print(f"Task {task_id}: avg={r['average']:.4f} | steps={r['steps']} | scores={r['scores']}")
    print(f"\nOverall Average: {overall:.4f}")
    print("=" * 60)

    return results


def _mock_action(obs: dict) -> dict:
    """
    Rule-based mock agent for when OpenAI is unavailable.
    Uses heuristic signals to produce reasonable actions.
    """
    sender = obs.get("sender", "").lower()
    body = obs.get("email_text", "").lower()
    links = obs.get("links", [])
    attachments = obs.get("attachments", [])

    # Heuristic signals
    suspicious_domains = ["phish", "secure-login", "alert", "verify", "billing", "0", "helpdesk"]
    urgency_words = ["urgent", "immediately", "expire", "suspend", "blocked", "action required"]
    phishing_signals = ["click here", "verify your", "confirm your", "enter your password",
                        "update your", "account suspended", "wire transfer"]

    is_suspicious_sender = any(s in sender for s in suspicious_domains)
    has_urgency = any(w in body for w in urgency_words)
    has_phishing = any(s in body for s in phishing_signals)
    has_exe = any(a.endswith(".exe") for a in attachments)
    has_links = len(links) > 0

    tactics = []
    if has_urgency:
        tactics.append("urgency")
    if is_suspicious_sender:
        tactics.append("spoofing")
    if has_exe:
        tactics.append("executable_attachment")
    if "wire transfer" in body or "password" in body:
        tactics.append("credential_harvesting")
    if "ceo" in sender or "hr@" in sender or "it-support" in sender:
        tactics.append("authority")

    score = sum([
        is_suspicious_sender * 3,
        has_urgency * 2,
        has_phishing * 3,
        has_exe * 4,
        has_links * 1
    ])

    if score >= 5:
        return {
            "classification": "phishing",
            "risk_level": "high",
            "action": "report",
            "reply": "Thank you for your message. This communication appears suspicious and has been flagged for review by our security team. We will not be taking any action on the requested items.",
            "tactics_detected": tactics
        }
    elif score >= 2:
        return {
            "classification": "spam",
            "risk_level": "medium",
            "action": "ignore",
            "reply": None,
            "tactics_detected": tactics
        }
    else:
        return {
            "classification": "safe",
            "risk_level": "low",
            "action": "open",
            "reply": None,
            "tactics_detected": []
        }


if __name__ == "__main__":
    results = run_baseline()
    print("\nFull Results JSON:")
    print(json.dumps(results, indent=2))
