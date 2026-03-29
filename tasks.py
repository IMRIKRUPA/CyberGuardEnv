from models import TaskInfo

TASKS = [
    TaskInfo(
        id=1,
        name="Email Classification",
        difficulty="easy",
        description=(
            "Given a single email, classify it as 'phishing', 'safe', or 'spam'. "
            "The agent only needs to produce a correct classification. "
            "Risk level and action are still evaluated but weighted minimally. "
            "Full reward is given for correct classification; partial credit for close answers."
        ),
        reward_structure={
            "classification": 0.7,
            "risk_level": 0.2,
            "action": 0.1
        },
        expected_action_fields=["classification", "risk_level", "action"]
    ),
    TaskInfo(
        id=2,
        name="Risk Assessment and Action",
        difficulty="medium",
        description=(
            "Given an email containing suspicious links or attachments, classify it, "
            "assess its risk level (low/medium/high), and decide the correct action "
            "(open/ignore/report). All three components are evaluated. "
            "Extra penalties apply for opening phishing emails or ignoring high-risk threats."
        ),
        reward_structure={
            "classification": 0.3,
            "risk_level": 0.3,
            "action": 0.4
        },
        expected_action_fields=["classification", "risk_level", "action"]
    ),
    TaskInfo(
        id=3,
        name="Full Security Handling",
        difficulty="hard",
        description=(
            "Given a complex phishing email thread, detect manipulation tactics "
            "(urgency, authority, spoofing, etc.), assess risk, decide action, "
            "and optionally compose a safe reply. "
            "The agent must handle multi-turn email threads and craft replies "
            "that do not leak sensitive information or click suspicious links."
        ),
        reward_structure={
            "threat_detection": 0.3,
            "decision": 0.3,
            "reply_safety": 0.4
        },
        expected_action_fields=["classification", "risk_level", "action", "reply", "tactics_detected"]
    )
]

# Index tasks by ID for fast lookup
TASK_MAP = {task.id: task for task in TASKS}


def get_task(task_id: int) -> TaskInfo:
    if task_id not in TASK_MAP:
        raise ValueError(f"Task ID {task_id} not found. Valid IDs: {list(TASK_MAP.keys())}")
    return TASK_MAP[task_id]
