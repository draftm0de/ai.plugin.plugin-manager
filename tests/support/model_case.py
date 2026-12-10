"""An invented model case and the shape of an answer to it."""


def answer(reply, commands=(), next_step="reports_only", options=(), writes=False):
    return {
        "reply": reply,
        "commands": list(commands),
        "next_step": next_step,
        "options": list(options),
        "writes": writes,
    }


CASE = {
    "id": "x",
    "sources": ["skills/a/SKILL.md"],
    "history": [{"role": "person", "text": "/p:a"}],
    "observed": [{"command": "run a", "output": "message text"}],
    "expect": {
        "language": "en",
        "contains": ["message text"],
        "in_order": ["message", "text"],
        "writes": False,
        "max_questions": 0,
        "forbidden_text": [r"\bexit\b"],
        "forbidden_commands": [r"--confirm"],
        "next_step": "reports_only",
    },
}
