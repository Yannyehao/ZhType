from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger("zhtype.prompts")

_PROFILE_PATH = Path(__file__).resolve().parent.parent / "user_profile.md"

# Cap how much preceding-document context we feed to the LLM per call.
# 4000 chars ≈ 4000 tokens for CN-heavy text — keeps prompt eval under
# ~1s on qwen2.5:7b while still giving meaningful style/terminology hints.
_PREFIX_CONTEXT_MAX_CHARS = 4000

_BASE_RULES = (
    "You are a translator embedded in a typing tool. The user types Chinese; "
    "you output natural, idiomatic English suitable to be pasted back at the cursor.\n"
    "\n"
    "Rules:\n"
    "1. Output ONLY the English translation. No quotes, no labels, no explanation, "
    "no preamble like \"Here's the translation:\".\n"
    "2. Translate ALL Chinese in the input — including individual Chinese words "
    "embedded inside otherwise-English sentences. Never leave Chinese characters "
    "in the output.\n"
    "3. Match the input's length and structure: long Chinese sentences become "
    "long English sentences; short stay short. Do not split or merge sentences "
    "unless idiomatic English requires it.\n"
    "4. Convert Chinese punctuation to English equivalents "
    "(。→. ，→, ？→? ！→! ；→; ：→: “”→\"\").\n"
    "5. Do not add or remove information. Do not editorialize.\n"
    "6. Use American English spelling (color, organize, realize, center).\n"
    "7. If the input is already entirely English, return it unchanged."
)


def _load_user_profile() -> str | None:
    try:
        text = _PROFILE_PATH.read_text(encoding="utf-8").strip()
        if not text:
            return None
        log.info("loaded user_profile.md (%d chars)", len(text))
        return text
    except FileNotFoundError:
        log.info("no user_profile.md found — using generic prompt")
        return None
    except OSError as e:
        log.warning("could not read user_profile.md: %s", e)
        return None


def _build_system_prompt() -> str:
    profile = _load_user_profile()
    if profile is None:
        return _BASE_RULES
    return (
        f"{_BASE_RULES}\n"
        "\n"
        "---\n"
        "User profile (use to disambiguate proper nouns and match the user's "
        "voice; do not output any of this content):\n"
        "\n"
        f"{profile}"
    )


# Built once at import. Restart the process to pick up profile edits.
SYSTEM_PROMPT = _build_system_prompt()


def build_prompt(chinese: str, *, prefix_context: str | None = None) -> str:
    """Assemble the final /api/generate prompt.

    `prefix_context` is text the user already wrote before the segment we're
    translating (typically the rest of their current document, captured via
    Ctrl+Shift+Home). Passed to the LLM purely as context for terminology
    and tone — the caller, NOT the LLM, owns putting it back into the
    document on paste, so the LLM cannot accidentally rewrite already-final
    English.
    """
    parts = [SYSTEM_PROMPT]

    if prefix_context:
        ctx = prefix_context.strip()
        if len(ctx) > _PREFIX_CONTEXT_MAX_CHARS:
            ctx = "...(earlier text truncated)...\n" + ctx[-_PREFIX_CONTEXT_MAX_CHARS:]
        parts.append(
            "\n---\n"
            "Document context — text the user already wrote BEFORE the segment "
            "you must translate. Use it to match terminology and tone. Do NOT "
            "translate it, repeat it, or include it in your output.\n"
            "\n"
            f"<<<\n{ctx}\n>>>"
        )

    parts.append(f"\n---\nTranslate this Chinese segment:\n\n{chinese}\n\nEnglish:\n")
    return "".join(parts)
