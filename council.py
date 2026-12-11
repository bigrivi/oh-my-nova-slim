"""Council multi-model deliberation helpers (stdlib only).

Pure functions behind the plugin's ``council`` tool: several configured
models answer one question independently, then a synthesizer model merges
the answers into a structured report. No nova/novakit imports here so the
module stays unit-testable without the host.
"""

from __future__ import annotations

import re

CONSENSUS_VALUES = ("unanimous", "majority", "split")

COUNCIL_SCHEMA: dict = {
    "type": "object",
    "properties": {
        "question": {
            "type": "string",
            "description": "The question every councillor answers independently.",
        },
        "councillors": {
            "type": "array",
            "items": {"type": "string"},
            "description": 'Models answering in parallel, each as "provider/model".',
        },
        "synthesizer": {
            "type": "string",
            "description": (
                'Model merging the answers, as "provider/model". '
                "Defaults to councillors[0]."
            ),
        },
    },
    "required": ["question", "councillors"],
}

_CONSENSUS_RE = re.compile(r"consensus\s*:\s*(unanimous|majority|split)", re.IGNORECASE)


def parse_councillor(spec: str) -> tuple[str, str] | None:
    """Split a ``provider/model`` spec; None when either side is empty."""
    provider, sep, model = spec.partition("/")
    if not sep:
        return None
    provider, model = provider.strip(), model.strip()
    if not provider or not model:
        return None
    return provider, model


def build_synthesis_prompt(
    question: str, results: list[tuple[str, str]]
) -> str:
    """Build the prompt asking the synthesizer for a structured report."""
    lines = [
        "Several models answered the same question independently.",
        "Merge their answers into one structured council report.",
        "Start your response with exactly one line of the form",
        "`consensus: unanimous|majority|split`",
        "(`unanimous` = all agree, `majority` = most agree, `split` = no clear majority),",
        "then give the synthesized answer.",
        "",
        f"Question: {question}",
    ]
    for spec, answer in results:
        lines += ["", f"--- answer from {spec} ---", answer]
    return "\n".join(lines)


def parse_consensus(text: str) -> str:
    """Read the ``consensus: <x>`` verdict; ``unknown`` when absent."""
    match = _CONSENSUS_RE.search(text)
    if match is None:
        return "unknown"
    return match.group(1).lower()


def format_council(
    question: str, results: list[tuple[str, str]], synthesis: str
) -> str:
    """Render the final council report (question is context, not repeated)."""
    details = "\n".join(f"- {spec}: {answer}" for spec, answer in results)
    return (
        "## Council Response\n"
        f"{synthesis}\n"
        "\n"
        "## Per-Councillor Details\n"
        f"{details}\n"
        "\n"
        "## Council Summary\n"
        f"consensus: {parse_consensus(synthesis)}\n"
    )
