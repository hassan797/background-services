"""Tests for request validation."""
import pytest
from pydantic import ValidationError

from app.models import (
    JobRequest,
    TaskType,
    validate_params,
    SumParams,
    SleepParams,
)


def test_valid_job_request():
    req = JobRequest(task_type="sum", params={"numbers": [1, 2, 3]})
    assert req.task_type == TaskType.sum


def test_unknown_task_type_rejected():
    with pytest.raises(ValidationError):
        JobRequest(task_type="not_a_real_task", params={})


def test_sum_params_need_at_least_one_number():
    with pytest.raises(ValidationError):
        SumParams(numbers=[])


def test_sleep_params_upper_bound():
    # 30 is the max, so 31 should fail.
    with pytest.raises(ValidationError):
        SleepParams(seconds=31)


def test_validate_params_helper():
    validated = validate_params(TaskType.reverse, {"text": "hi"})
    assert validated.text == "hi"


def test_validate_params_rejects_bad_input():
    with pytest.raises(ValidationError):
        validate_params(TaskType.sum, {"numbers": "not a list"})
