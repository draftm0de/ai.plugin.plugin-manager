"""The questions the Manager skills ask, in German and English (R55). The wording is data in skills/_shared/messages.

A flow shows a question and its choices unchanged and only replaces the {placeholders}. The same wording stands in the
documentation pages of the skills; a test compares them. The question before writing and the failure messages are built
in messages.py."""

from .messages import pick


def questions(language, texts, plugin):
    """Every question in one language: {id: {question, choices}}, plus the two fixed choices of a write question. The name of
    the running plugin replaces {plugin}; it comes from the context, never from the wording."""
    found = {
        key: dict(entry, question=entry["question"].replace("{plugin}", plugin))
        for key, entry in texts.section("questions", pick(language)).items()
    }
    found["language"] = texts.neutral(
        "language_question"
    )  # asked before any language is known, therefore in both
    found["write"] = {
        "question": "{write_request}",
        "choices": texts.section("yes_no", pick(language)),
    }
    return found
