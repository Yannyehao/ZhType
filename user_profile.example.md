# User Profile — example template

Copy this file to `user_profile.md` (gitignored) and fill in your own
context. The translator loads `user_profile.md` at startup and injects
its contents into the SYSTEM prompt so the LLM knows who is writing
and how to render their Chinese into English.

If `user_profile.md` is missing, the translator falls back to a generic
prompt — translation will still work, just with no personalization.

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

## Translation preferences

- **Length**: [Match input length? Always concise? Always full sentences?]
- **Register**: [Formal / neutral / casual; switch by context?]
- **Spelling**: [American / British English]
- **Mixed input**: [Translate all Chinese? Leave Chinese proper nouns as-is?]
- **Punctuation**: [Convert Chinese punctuation to English? Keep some?]
- **Primary use cases**: [Where do you mainly use ZhType — Notion, email,
  Slack, code comments, prompts?]

---

## Proper-noun glossary

| Chinese / variant | English form |
|---|---|
| [variant 1, variant 2] | `Canonical Form` |

Add entries any time the LLM gets a name wrong. Variants on the left
should include common typos and case variations the user actually types.
