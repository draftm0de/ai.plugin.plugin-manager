"""The questions the Manager skills ask, in German and English (R55). The wording is data in skills/_shared/messages.

A flow shows a question and its choices unchanged and only replaces the {placeholders}. The same wording stands in the
documentation pages of the skills; a test compares them. The question before writing and the failure messages are built
in messages.py."""
import messages_base

from .messages import pick


def questions(language=None, texts=None):
    """Every question in one language: {id: {question, choices}}, plus the two fixed choices of a write question."""
    texts = texts or messages_base.Texts()
    found = dict(texts.section('questions', pick(language)))
    found['language'] = texts.neutral('language_question')  # asked before any language is known, therefore in both
    found['write'] = {'question': '{write_request}', 'choices': texts.section('yes_no', pick(language))}
    return found
