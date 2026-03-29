"""
CyberGuardEnv - Core Environment Logic
Implements the OpenEnv interface: reset(), step(), state()
"""

import json
import random
from pathlib import Path
from typing import Optional, Tuple, List, Dict, Any

from models import Action, Observation, Reward, StateResponse
from tasks import TASKS, get_task
from grader import grade_action, EMAIL_MAP


# Email IDs grouped by difficulty / task suitability
TASK_EMAIL_MAP = {
    1: ["email_001", "email_002", "email_003", "email_007"],        # easy
    2: ["email_004", "email_005", "email_006", "email_008"],        # medium
    3: ["email_thread_001", "email_thread_002"]                     # hard
}


def _email_to_observation(email_data: dict, step_number: int) -> Observation:
    return Observation(
        email_id=email_data["email_id"],
        email_text=email_data["body"],
        sender=email_data["sender"],
        subject=email_data["subject"],
        links=email_data.get("links", []),
        attachments=email_data.get("attachments", []),
        history=email_data.get("history", None),
        step_number=step_number
    )


class CyberGuardEnv:
    """
    Stateful email security environment.

    Supports three tasks of increasing difficulty. An episode consists of
    processing all emails assigned to a task. Each step presents one email
    and requires a classification/action response.
    """

    def __init__(self):
        self.current_task_id: Optional[int] = None
        self.current_task: Optional[dict] = None
        self.episode_emails: List[dict] = []
        self.current_step: int = 0
        self.total_steps: int = 0
        self.done: bool = True
        self.current_observation: Optional[Observation] = None
        self.cumulative_reward: float = 0.0
        self.action_history: List[Dict[str, Any]] = []
        self.score_history: List[float] = []

    def reset(self, task_id: Optional[int] = None) -> Observation:
        """
        Reset the environment to a fresh state.
        If task_id is None, randomly selects a task.
        Returns the first Observation.
        """
        if task_id is None:
            task_id = random.choice([1, 2, 3])

        task = get_task(task_id)

        # Gather emails for this task
        email_ids = TASK_EMAIL_MAP.get(task_id, TASK_EMAIL_MAP[1])
        emails = [EMAIL_MAP[eid] for eid in email_ids if eid in EMAIL_MAP]

        if not emails:
            raise RuntimeError(f"No emails found for task_id={task_id}")

        self.current_task_id = task_id
        self.current_task = task.model_dump()
        self.episode_emails = emails
        self.current_step = 0
        self.total_steps = len(emails)
        self.done = False
        self.cumulative_reward = 0.0
        self.action_history = []
        self.score_history = []

        self.current_observation = _email_to_observation(
            self.episode_emails[0], step_number=0
        )
        return self.current_observation

    def step(self, action: Action) -> Tuple[Optional[Observation], Reward, bool, Dict[str, Any]]:
        """
        Process an action for the current email.
        Returns (next_observation, reward, done, info).
        """
        if self.done:
            raise RuntimeError("Episode is done. Call reset() first.")
        if self.current_observation is None:
            raise RuntimeError("Environment not initialized. Call reset() first.")

        current_email = self.episode_emails[self.current_step]
        email_id = current_email["email_id"]

        # Grade the action
        grade = grade_action(
            task_id=self.current_task_id,
            email_id=email_id,
            action=action
        )

        # Build reward
        reward = Reward(
            total=grade.score,
            breakdown=grade.breakdown,
            penalties=grade.penalties,
            feedback=grade.feedback
        )

        self.cumulative_reward += grade.score
        self.score_history.append(grade.score)

        # Record action in history
        self.action_history.append({
            "step": self.current_step,
            "email_id": email_id,
            "action": action.model_dump(),
            "score": grade.score,
            "feedback": grade.feedback,
            "passed": grade.passed
        })

        self.current_step += 1

        # Check if episode is complete
        if self.current_step >= self.total_steps:
            self.done = True
            next_observation = None
            info = {
                "episode_complete": True,
                "total_steps": self.total_steps,
                "cumulative_reward": round(self.cumulative_reward, 4),
                "average_reward": round(self.cumulative_reward / self.total_steps, 4),
                "all_passed": all(s >= 0.6 for s in self.score_history),
                "grader_feedback": grade.feedback
            }
        else:
            next_email = self.episode_emails[self.current_step]
            next_observation = _email_to_observation(next_email, step_number=self.current_step)
            self.current_observation = next_observation
            info = {
                "episode_complete": False,
                "step": self.current_step,
                "remaining_steps": self.total_steps - self.current_step,
                "grader_feedback": grade.feedback,
                "step_passed": grade.passed
            }

        return next_observation, reward, self.done, info

    def state(self) -> StateResponse:
        """Return the full current environment state."""
        return StateResponse(
            task_id=self.current_task_id,
            current_step=self.current_step,
            total_steps=self.total_steps,
            done=self.done,
            cumulative_reward=round(self.cumulative_reward, 4),
            current_observation=self.current_observation,
            action_history=self.action_history,
            score_history=self.score_history
        )
