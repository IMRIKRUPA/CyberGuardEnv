from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional
import subprocess
import sys

from env import CyberGuardEnv
from models import Action, StepResponse, StateResponse, TasksResponse, GraderRequest, GraderResponse, ResetResponse

app = FastAPI(
    title="CyberGuardEnv",
    description="OpenEnv environment for enterprise email security and response simulation",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global environment instance (stateful)
env = CyberGuardEnv()


@app.post("/reset", response_model=ResetResponse, summary="Reset the environment and start a new episode")
def reset(task_id: Optional[int] = None):
    """
    Reset the environment. Optionally specify a task_id (1, 2, or 3).
    Returns the initial observation.
    """
    observation = env.reset(task_id=task_id)
    return ResetResponse(
        observation=observation,
        task_id=env.current_task_id,
        task_description=env.current_task["description"],
        message="Environment reset successfully."
    )


@app.post("/step", response_model=StepResponse, summary="Submit an action and receive feedback")
def step(action: Action):
    """
    Submit an action for the current email observation.
    Returns the next observation, reward, done flag, and info dict.
    """
    if env.done:
        raise HTTPException(status_code=400, detail="Episode is done. Call /reset to start a new episode.")
    if env.current_observation is None:
        raise HTTPException(status_code=400, detail="Environment not initialized. Call /reset first.")

    observation, reward, done, info = env.step(action)
    return StepResponse(
        observation=observation,
        reward=reward,
        done=done,
        info=info
    )


@app.get("/state", response_model=StateResponse, summary="Get current environment state")
def state():
    """
    Returns the current environment state including history of all steps.
    """
    return env.state()


@app.get("/tasks", response_model=TasksResponse, summary="List all available tasks")
def tasks():
    """
    Returns all available tasks with descriptions and reward structures.
    """
    from tasks import TASKS
    return TasksResponse(tasks=TASKS)


@app.post("/grader", response_model=GraderResponse, summary="Grade a completed episode")
def grader(request: GraderRequest):
    """
    Grade an action against a specific task and email.
    Returns a deterministic score and breakdown.
    """
    from grader import grade_action
    result = grade_action(
        task_id=request.task_id,
        email_id=request.email_id,
        action=request.action
    )
    return result


@app.get("/baseline", summary="Run the baseline OpenAI agent across all tasks")
def baseline():
    """
    Executes baseline.py which runs the OpenAI agent against all tasks.
    Returns collected results and scores.
    """
    try:
        result = subprocess.run(
            [sys.executable, "baseline.py"],
            capture_output=True,
            text=True,
            timeout=120
        )
        return {
            "stdout": result.stdout,
            "stderr": result.stderr,
            "returncode": result.returncode,
            "message": "Baseline agent run complete."
        }
    except subprocess.TimeoutExpired:
        raise HTTPException(status_code=504, detail="Baseline script timed out after 120 seconds.")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error running baseline: {str(e)}")


@app.get("/", summary="Health check")
def root():
    return {
        "environment": "CyberGuardEnv",
        "version": "1.0.0",
        "status": "running",
        "endpoints": ["/reset", "/step", "/state", "/tasks", "/grader", "/baseline"]
    }
