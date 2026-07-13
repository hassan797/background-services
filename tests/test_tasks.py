"""Unit tests for the task handlers.

Notice there's no FastAPI app and no database here -- the handlers are just
async functions, so we can call them directly and check the output. This is
the main reason the work logic was kept separate from everything else.
"""
from app.tasks import handle_sum, handle_sleep, handle_reverse, get_handler
from app.models import TaskType


async def test_sum_adds_numbers():
    result = await handle_sum({"numbers": [1, 2, 3, 4]})
    assert result == {"sum": 10}


async def test_sum_with_floats():
    result = await handle_sum({"numbers": [1.5, 2.5]})
    assert result["sum"] == 4.0


async def test_reverse():
    result = await handle_reverse({"text": "hello"})
    assert result == {"reversed": "olleh"}


async def test_sleep_returns_duration():
    # Short sleep so the test stays fast.
    result = await handle_sleep({"seconds": 0.01})
    assert result == {"slept_for": 0.01}


def test_get_handler_returns_right_function():
    assert get_handler(TaskType.sum) is handle_sum
    assert get_handler(TaskType.reverse) is handle_reverse
