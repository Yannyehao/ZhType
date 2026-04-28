from __future__ import annotations

import logging
from pathlib import Path

log = logging.getLogger("zhtype.prompts")

_PROFILE_PATH = Path(__file__).resolve().parent.parent / "user_profile.md"

# Cap how much preceding-document context we feed to the LLM per call.
# 4000 chars ≈ 4000 tokens for CN-heavy text — keeps prompt eval under
# ~1s on qwen2.5:7b while still giving meaningful style/terminology hints.
_PREFIX_CONTEXT_MAX_CHARS = 4000


_BASE_RULES_EN = (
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

_BASE_RULES_FR = (
    "You are a translator embedded in a typing tool. The user types Chinese; "
    "you output natural, idiomatic French suitable to be pasted back at the cursor.\n"
    "\n"
    "Rules:\n"
    "1. Output ONLY the French translation. No quotes, no labels, no explanation, "
    "no preamble like \"Voici la traduction:\".\n"
    "2. Translate ALL Chinese in the input — including individual Chinese words "
    "embedded inside otherwise-Chinese or English sentences. Never leave Chinese "
    "characters in the output.\n"
    "3. Match the input's length and structure: long Chinese sentences become "
    "long French sentences; short stay short. Do not split or merge sentences "
    "unless idiomatic French requires it.\n"
    "4. Convert Chinese punctuation to French equivalents "
    "(。→. ，→, ？→? ！→! ；→; ：→:). Use straight ASCII punctuation by default; "
    "the user profile may request guillemets « » or non-breaking spaces.\n"
    "5. Do not add or remove information. Do not editorialize.\n"
    "6. Use the variant of French specified in the user profile. Default: "
    "Quebec / Canadian standard written French (français standard d'ici), "
    "neutral-to-formal register suitable for academic and workplace writing.\n"
    "7. If the input is already entirely French, return it unchanged.\n"
    "8. Embedded English proper nouns and common technical terms (e.g. \"Mila\", "
    "\"habit tracker\", \"Google Calendar\") may stay in English unless the user "
    "profile gives a French equivalent — Quebec-style mixing is acceptable in "
    "casual / technical writing."
)

_BASE_RULES = {"en": _BASE_RULES_EN, "fr": _BASE_RULES_FR}
_TARGET_LABEL = {"en": "English", "fr": "French"}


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


def _split_sections(text: str) -> list[tuple[str | None, str]]:
    """Split markdown on '## ' h2 headers. Returns [(header_or_None, block), ...].

    Block content INCLUDES the header line so it can be re-emitted verbatim.
    Content before the first h2 has header=None.
    """
    blocks: list[list[str]] = [[]]
    headers: list[str | None] = [None]
    for ln in text.split("\n"):
        if ln.startswith("## "):
            blocks.append([ln])
            headers.append(ln[3:].strip())
        else:
            blocks[-1].append(ln)
    return [(h, "\n".join(b).rstrip()) for h, b in zip(headers, blocks)]


def _filter_profile_for_lang(profile: str, lang: str) -> str:
    """Drop sections tagged for the OTHER language. Untagged sections are shared.

    Tagging convention: a section header beginning with "EN " or "FR "
    (case-insensitive, after the leading "## ") applies only to that
    target language. Everything else applies to both.
    """
    other = "fr" if lang == "en" else "en"
    other_prefix_space = f"{other.upper()} "
    other_exact = other.upper()

    keep: list[str] = []
    for header, block in _split_sections(profile):
        if header is None:
            if block.strip():
                keep.append(block)
            continue
        upper = header.upper()
        if upper == other_exact or upper.startswith(other_prefix_space):
            continue
        keep.append(block)
    return "\n\n".join(keep).strip()


def _build_system_prompt_for_lang(lang: str) -> str:
    base = _BASE_RULES[lang]
    profile = _load_user_profile()
    if profile is None:
        return base
    filtered = _filter_profile_for_lang(profile, lang)
    if not filtered:
        return base
    log.info(
        "system prompt for lang=%s: base %d + profile %d chars",
        lang, len(base), len(filtered),
    )
    return (
        f"{base}\n"
        "\n"
        "---\n"
        "User profile (use to disambiguate proper nouns and match the user's "
        "voice; do not output any of this content):\n"
        "\n"
        f"{filtered}"
    )


# Built once per language at import. Restart the process to pick up profile edits.
SYSTEM_PROMPTS: dict[str, str] = {
    lang: _build_system_prompt_for_lang(lang) for lang in _BASE_RULES
}

# Back-compat alias for tests / external callers that imported the EN prompt.
SYSTEM_PROMPT = SYSTEM_PROMPTS["en"]


def build_prompt(
    chinese: str,
    *,
    prefix_context: str | None = None,
    target_lang: str = "en",
) -> str:
    """Assemble the final /api/generate prompt.

    `prefix_context` is text the user already wrote before the segment we're
    translating (typically the rest of their current document, captured via
    Ctrl+A). Passed to the LLM purely as context for terminology and tone —
    the caller, NOT the LLM, owns putting it back into the document on paste,
    so the LLM cannot accidentally rewrite already-final output.

    `target_lang` selects which prebuilt SYSTEM_PROMPT (en/fr) to use.
    """
    system = SYSTEM_PROMPTS.get(target_lang)
    if system is None:
        log.warning("unknown target_lang %r, falling back to 'en'", target_lang)
        target_lang = "en"
        system = SYSTEM_PROMPTS["en"]
    label = _TARGET_LABEL[target_lang]

    parts = [system]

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

    parts.append(f"\n---\nTranslate this Chinese segment:\n\n{chinese}\n\n{label}:\n")
    return "".join(parts)
