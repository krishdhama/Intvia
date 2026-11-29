"""Versioned prompt files (TDD §3.10): v<N>_<node>.md, with `<!-- system -->` and `<!-- user -->`.

Untrusted text (resume, JD, transcripts, profiles) only enters through `data()`, which wraps it
in per-call nonce delimiters after stripping anything that looks like a delimiter.
"""

import re
import secrets
from functools import cache
from importlib.resources import files
from string import Template

from intvia.providers.llm import Message

VERSION = 1
_DELIM = re.compile(r"</?\s*data\b[^>]*>", flags=re.IGNORECASE)
_SPLIT = re.compile(r"<!--\s*(?:system|user)\s*-->")


def _read(name: str) -> str:
    return (files("intvia.graph.prompts") / f"v{VERSION}_{name}.md").read_text(encoding="utf-8")


@cache
def _load(node: str) -> tuple[Template, Template]:
    _, system, user = _SPLIT.split(_read(node))
    shared = _read("shared").strip()
    return Template(system.strip().replace("$shared_rules", shared)), Template(user.strip())


def render(node: str, **values: str) -> list[Message]:
    """System + user messages for `node`. A missing placeholder value raises KeyError."""
    system, user = _load(node)
    return [
        {"role": "system", "content": system.substitute(values)},
        {"role": "user", "content": user.substitute(values)},
    ]


def data(kind: str, text: str) -> str:
    """Wrap untrusted text: `<data id="7f3a" kind="resume"> ... </data id="7f3a">`."""
    nonce = secrets.token_hex(2)
    clean = _DELIM.sub("", text)
    return f'<data id="{nonce}" kind="{kind}">\n{clean}\n</data id="{nonce}">'


def version(node: str) -> str:
    return f"v{VERSION}_{node}"
