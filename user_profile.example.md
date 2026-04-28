# User Profile — example template

Copy this file to `user_profile.md` (gitignored) and fill in your own
context. The translator loads `user_profile.md` at startup and injects
its contents into the SYSTEM prompt.

**Section tagging**: headers starting with `## EN ` apply only when the
target language is English; `## FR ` headers apply only when target is
French; everything else (e.g. `## Who I am`) applies to both. Restart
the process to pick up edits.

If `user_profile.md` is missing entirely, the translator falls back to a
generic prompt — translation still works, just without personalization.

---

## Who I am

**Work**
[1–3 sentences: role, employer, current project, relevant background.
Helps the LLM pick the right register and recognize work-related terms.]

**Personal**
[1–3 sentences: where you live, key relationships you mention often,
hobbies / interests / authors you reference. Helps the LLM not mistranslate
proper nouns (names of partners, pets, places, books, teachers).]

---

## EN Translation preferences

- **Length**: [Match input length? Always concise? Always full sentences?]
- **Register**: [Formal / neutral / casual; switch by context?]
- **Spelling**: [American / British English]
- **Mixed input**: [Translate all Chinese? Leave Chinese proper nouns as-is?]
- **Punctuation**: [Convert Chinese punctuation to English? Keep some?]
- **Primary use cases**: [Where do you mainly use ZhType — Notion, email,
  Slack, code comments, prompts?]

---

## FR Translation preferences

- **Variant**: [Quebec / Canadian standard French (français standard
  d'ici) — recommended if you live in QC; or France standard.]
- **Register**: [Formal / neutral / casual; tutoyer vs vouvoyer?]
- **Length**: [Match input length? Always concise?]
- **Mixed input**: [Translate all Chinese; preserve embedded English
  technical terms (Quebec-style mixing) or fully francize?]
- **Punctuation**: [ASCII (. , ? ! ; :) or guillemets « » with
  non-breaking spaces?]
- **Spelling**: [OQLF preferences? Pre/post-1990 reform?]
- **Primary use cases**: [UdeM coursework, QC government email, bilingual
  notes, etc.]

---

## EN Proper-noun glossary

| Chinese / variant | English form |
|---|---|
| [variant 1, variant 2] | `Canonical English form` |

Add entries any time the LLM gets a name wrong. Variants on the left
should include common typos and case variations the user actually types.

---

## FR Proper-noun glossary

Same idea, but with French forms — only needed for names that differ
from their English form. Names not listed default to "preserve as-is".

| Chinese / variant | French form |
|---|---|
| [variant 1, variant 2] | `Forme française canonique` |
