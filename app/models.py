"""Pydantic models used for request validation and API responses.

I tried to keep the validation in one place instead of scattering checks
around the endpoints. Each task type has its own params model so bad input
gets rejected early with a clear message about what's wrong.
"""
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class TaskType(str, Enum):
    sum = "sum"
    sleep = "sleep"
    reverse = "reverse"


# --- Params for each task type -------------------------------------------
# These get validated separately (see validate_params) because we only
# know which task type we're dealing with at runtime.

class SumParams(BaseModel):
    numbers: list[float] = Field(
        ..., min_length=1, description="List of numbers to add together"
    )


class SleepParams(BaseModel):
    # Keep an upper bound so a single job can't block a worker forever.
    seconds: float = Field(
        ..., gt=0, le=30, description="How long the (fake) task should take"
    )


class ReverseParams(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)


PARAMS_BY_TYPE = {
    TaskType.sum: SumParams,
    TaskType.sleep: SleepParams,
    TaskType.reverse: ReverseParams,
}


def validate_params(task_type: TaskType, params: dict) -> BaseModel:
    """Validate a raw params dict against the model for its task type.

    Raises pydantic.ValidationError if it doesn't match. The create
    endpoint catches that and turns it into a 422 response.
    """
    model = PARAMS_BY_TYPE[task_type]
    return model(**params)


# --- Request / response models -------------------------------------------

class JobRequest(BaseModel):
    task_type: TaskType
    params: dict[str, Any] = Field(default_factory=dict)


class JobResponse(BaseModel):
    id: str
    task_type: str
    status: str
    params: dict[str, Any] = {}
    result: Optional[Any] = None
    error: Optional[str] = None
    created_at: str
    updated_at: str
