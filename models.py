from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any, Literal


class Observation(BaseModel):
    email_id: str = Field(..., description="Unique identifier for the email")
    email_text: str = Field(..., description="Full body text of the email")
    sender: str = Field(..., description="Email sender address")
    subject: str = Field(..., description="Email subject line")
    links: List[str] = Field(default_factory=list, description="URLs found in the email")
    attachments: List[str] = Field(default_factory=list, description="Attachment filenames")
    history: Optional[List[Dict[str, str]]] = Field(None, description="Prior email thread history (for hard tasks)")
    step_number: int = Field(0, description="Current step number in the episode")


class Action(BaseModel):
    classification: Literal["phishing", "safe", "spam"] = Field(
        ..., description="Email classification decision"
    )
    risk_level: Literal["low", "medium", "high"] = Field(
        ..., description="Assessed risk level of the email"
    )
    action: Literal["open", "ignore", "report"] = Field(
        ..., description="Action taken on the email"
    )
    reply: Optional[str] = Field(
        None, description="Optional reply text if a response is warranted"
    )
    tactics_detected: Optional[List[str]] = Field(
        None, description="Manipulation tactics identified (urgency, authority, spoofing, etc.)"
    )


class Reward(BaseModel):
    total: float = Field(..., ge=0.0, le=1.0, description="Total reward for this step (0.0–1.0)")
    breakdown: Dict[str, float] = Field(..., description="Per-component reward breakdown")
    penalties: Dict[str, float] = Field(default_factory=dict, description="Penalties applied")
    feedback: str = Field(..., description="Human-readable feedback on the action")


class StepResponse(BaseModel):
    observation: Optional[Observation]
    reward: Reward
    done: bool
    info: Dict[str, Any]


class ResetResponse(BaseModel):
    observation: Observation
    task_id: int
    task_description: str
    message: str


class StateResponse(BaseModel):
    task_id: Optional[int]
    current_step: int
    total_steps: int
    done: bool
    cumulative_reward: float
    current_observation: Optional[Observation]
    action_history: List[Dict[str, Any]]
    score_history: List[float]


class TaskInfo(BaseModel):
    id: int
    name: str
    difficulty: Literal["easy", "medium", "hard"]
    description: str
    reward_structure: Dict[str, float]
    expected_action_fields: List[str]


class TasksResponse(BaseModel):
    tasks: List[TaskInfo]


class GraderRequest(BaseModel):
    task_id: int = Field(..., description="Task ID (1, 2, or 3)")
    email_id: str = Field(..., description="Email ID from the dataset")
    action: Action = Field(..., description="The action to grade")


class GraderResponse(BaseModel):
    task_id: int
    email_id: str
    score: float = Field(..., ge=0.0, le=1.0)
    breakdown: Dict[str, float]
    penalties: Dict[str, float]
    feedback: str
    passed: bool
