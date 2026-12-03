"""Ask your data: a plain-English question becomes one of a fixed set of checked lookups.

No free-form SQL is ever built from the question, and no outside AI service is called, so nothing leaves the machine.
`understand` turns text into a Plan; `answer` runs the plan against the warehouse for a given user.
"""

from .answer import answer
from .understand import Vocab, understand

__all__ = ["Vocab", "answer", "understand"]
