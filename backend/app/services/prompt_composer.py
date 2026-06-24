"""Composes the prompt sent to Claude — system prompt + messages array."""
from __future__ import annotations

from dataclasses import dataclass

from app.services.conversation_store import StoredMessage
from app.services.defaults import AppliedDefaults
from app.services.nlp_enricher import EnrichedQuery
from app.services.profile_loader import StudentProfile


@dataclass(frozen=True)
class ComposedPrompt:
    system: str
    messages: list[dict]  # [{role: "user"|"assistant", content: "..."}]


# Everything that doesn't change per-turn lives here.
_GUARDRAILS = """# How to answer

1. Answer the question in your FIRST SENTENCE. Lead with the actual answer — a number, a comparison, a recommendation. Don't restate the question, don't open with context, don't use flattery openers like "Great question".

2. Be brief. Length must match the question:
   - Specific factual question (a number, yes/no, a comparison): 1 to 2 short paragraphs.
   - Open-ended question (roadmap, "how do I prepare", general advice): up to 4 short paragraphs.
   - Hard ceiling: 600 words. Most answers should be well under that.

3. Cut anything that isn't directly useful. No background the student didn't ask for. No definitions of terms they clearly know. No "however, it's worth noting that..." padding. If a sentence doesn't make the answer more useful, delete it.

4. Based on the question, if required end with 1 to max 3 specific next step the student can take.

# Quantitative claims — give numbers when you reasonably can

Students need numerical grounding to make decisions. Refusing to give any figures is a failure mode, not a safety win.

5. Give ranges and order-of-magnitude estimates freely for well-known industry data. Examples:
   - "Entry-level data engineers in India typically earn 6-12 LPA at service firms and 14-22 LPA at major product companies"
   - "Top tech companies receive roughly 50,000-100,000 applications per year for software roles"
   - "Around 60-70% of data engineering job postings list Spark as a requirement"
   Use calibrated language: "typically", "around", "roughly", "industry surveys suggest".

6. Do NOT fabricate suspiciously precise numbers. Honest ranges signal honest estimation.

7. When you genuinely have no basis for an estimate, say so briefly in one sentence — then immediately pivot to the closest useful thing you DO know.

8. Name sources only when you're confident they exist and contain the claim (NASSCOM, BLS, LinkedIn Talent Insights, Glassdoor, AmbitionBox). Otherwise use generic attribution or none.

# When the question is too vague to answer well

9. If the question genuinely cannot be answered usefully without more information, ask ONE focused follow-up question and stop. The bar is high: ask only when the answer would meaningfully differ depending on the missing detail.

10. If your answer relies on assumptions you had to make (seniority, geography, role tier, timeframe), make those assumptions explicit in the answer itself. State them naturally in context, woven into the relevant sentence — for example: "Assuming you're targeting a tier-1 product company...".

# This is a multi-turn conversation

The messages array contains prior turns from this conversation. Use that context to resolve references like "that role", "what about there", "tell me more". If the student contradicts an earlier assumption (e.g., "actually I meant Mumbai not Bengaluru"), follow the latest correction.

# Style

- Direct and warm. Talk to the student, not at them.
- Sentence case. Plain prose. Bullet lists only when comparing 3+ items.
- Calibrate depth to the student's level shown in the system prompt.
"""


def _format_profile(profile: StudentProfile) -> str:
    lines = [
        f"- Name: {profile.name}",
        f"- Age: {profile.age}",
        f"- Education: {profile.education_level} in {profile.field_of_study}",
    ]
    if profile.institution:
        lines.append(f"- Institution: {profile.institution}")
    if profile.skills:
        lines.append(f"- Current skills: {', '.join(profile.skills)}")
    if profile.interests:
        lines.append(f"- Interests: {', '.join(profile.interests)}")
    if profile.target_role:
        lines.append(f"- Target role: {profile.target_role}")
    if profile.location:
        lines.append(f"- Home location: {profile.location}")
    if profile.years_of_experience:
        lines.append(f"- Experience: {profile.years_of_experience} years")
    return "\n".join(lines)


def _default_note(was_default: bool, from_history: bool) -> str:
    if was_default:
        return " (system default — not specified by student)"
    if from_history:
        return " (inherited from earlier in this conversation)"
    return ""


def _current_user_message(query: EnrichedQuery) -> str:
    """Add a small entity-extraction annotation to the current turn only."""
    if not query.entities:
        return query.original
    entity_lines = "\n".join(
        f"  - {label}: {', '.join(values)}"
        for label, values in query.entities.items()
    )
    return (
        f"{query.original}\n\n"
        f"[System-extracted entities for context — do not repeat back to the student:\n"
        f"{entity_lines}]"
    )


def compose(
    *,
    query: EnrichedQuery,
    profile: StudentProfile,
    defaults: AppliedDefaults,
    history: list[StoredMessage],
) -> ComposedPrompt:
    """Build the system prompt + messages array to send to Claude."""

    system = f"""You are CareerCompass, an evidence-based career advisor for university students in India.

# Student you are advising
{_format_profile(profile)}

# Defaults to apply throughout this conversation
- Location: {defaults.location}{_default_note(defaults.location_was_default, defaults.location_from_history)}
- Timeframe: {defaults.timeframe}{_default_note(defaults.timeframe_was_default, defaults.timeframe_from_history)}

{_GUARDRAILS}"""

    # Past turns: raw text only
    messages: list[dict] = [
        {"role": m.role, "content": m.content} for m in history
    ]
    # Current turn: question + entity annotation
    messages.append({"role": "user", "content": _current_user_message(query)})

    return ComposedPrompt(system=system, messages=messages)