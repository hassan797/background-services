"""The actual work each job does.

These handlers are deliberately kept free of any database or web framework
code. That way they're easy to unit test on their own -- you just call the
function with a params dict and check what comes back (see
tests/test_tasks.py). Everything downstream just looks up the right handler
by task type and awaits it.
"""
import asyncio

from app.models import TaskType


async def handle_sum(params: dict):
    numbers = params["numbers"]
    return {"sum": sum(numbers)}


async def handle_sleep(params: dict):
    # Pretend to do something slow. Using asyncio.sleep (not time.sleep) so
    # the worker isn't blocked and can still handle other jobs meanwhile.
    seconds = params["seconds"]
    await asyncio.sleep(seconds)
    return {"slept_for": seconds}


async def handle_reverse(params: dict):
    text = params["text"]
    return {"reversed": text[::-1]}


# Map task types to their handler function.
HANDLERS = {
    TaskType.sum: handle_sum,
    TaskType.sleep: handle_sleep,
    TaskType.reverse: handle_reverse,
}


def get_handler(task_type: TaskType):
    """Look up the handler for a task type.

    task_type comes off a validated job so it should always be here, but
    we raise a clear error just in case a new type gets added to the enum
    without a matching handler.
    """
    handler = HANDLERS.get(task_type)
    if handler is None:
        raise ValueError(f"No handler registered for task type: {task_type}")
    return handler
