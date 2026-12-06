"""Local investment-lesson selection and formatting helpers."""

from typing import Optional

from src.data import note_manager

import re

from src.core.ticker_utils import extract_symbol as _extract_symbol
from src.data.context.freshness import (
    _fresh_hours, _recent_hours, _days_since, _hours_since,
    freshness_label, freshness_action, _action_directive, _best_freshness,
)
from src.data.context.skill_recommender import (
    _has_bought_not_sold, _screening_count, _has_recent_research,
    _has_exit_alert, _thesis_needs_review, _has_concern_notes, _recommend_skill,
)
from src.data.context.context_formatter import _format_context, _format_market_context

_MARKET_KEYWORDS = re.compile(r"(相場|市況|マーケット|market)", re.IGNORECASE)
_PF_KEYWORDS = re.compile(r"(PF|ポートフォリオ|portfolio)", re.IGNORECASE)


def _resolve_symbol(user_input: str) -> Optional[str]:
    return _extract_symbol(user_input)


def _is_market_query(text: str) -> bool:
    return bool(_MARKET_KEYWORDS.search(text))


def _is_portfolio_query(text: str) -> bool:
    return bool(_PF_KEYWORDS.search(text))


def _load_lessons(symbol: Optional[str] = None) -> list[dict]:
    """Load type=lesson notes from local JSON files.

    """
    return note_manager.load_notes(note_type="lesson", symbol=symbol)


def _select_relevant_lessons(
    lessons: list[dict],
    user_input: str,
    max_results: int = 5,
) -> list[dict]:
    """Select lessons most relevant to user input (KIK-569).

    Uses keyword overlap scoring on trigger + expected_action.
    """
    if not lessons or not user_input:
        return lessons[:max_results]

    try:
        from src.data.note_manager import _keyword_similarity
    except ImportError:
        return lessons[:max_results]

    input_lower = user_input.lower()

    scored = []
    for les in lessons:
        trigger = (les.get("trigger") or "").strip()
        expected = (les.get("expected_action") or "").strip()
        symbol = (les.get("symbol") or "").strip()
        content = (les.get("content") or "")[:80].strip()
        les_text = f"{trigger} {expected} {symbol} {content}".strip()

        # Keyword similarity (works for space-separated languages)
        score = _keyword_similarity(input_lower, les_text.lower())

        # Bonus: symbol appears in user input
        if symbol and symbol.lower() in input_lower:
            score += 0.3

        # Bonus: substring matching (handles Japanese without spaces)
        if trigger:
            trigger_lower = trigger.lower()
            # Check if any 2+ char substring from trigger appears in input
            for word in trigger_lower.split():
                if len(word) >= 2 and word in input_lower:
                    score += 0.2
                    break
            # Character n-gram overlap for non-space languages
            if score < 0.1:
                common = sum(1 for c in set(trigger_lower) if c in input_lower and c.strip())
                total = len(set(trigger_lower) | set(input_lower))
                if total > 0:
                    score += (common / total) * 0.3

        scored.append((score, les))

    # Sort by relevance, then by date for ties
    scored.sort(key=lambda x: (x[0], x[1].get("date", "")), reverse=True)
    return [les for _, les in scored[:max_results]]


def _format_lesson_section(lessons: list[dict]) -> str:
    """Format investment lessons as a markdown section for context injection.

    KIK-564: Detects potential contradictions between lessons and annotates.
    """
    if not lessons:
        return ""

    # KIK-564/570: Pre-compute conflict pairs using unified engine
    conflict_map = _find_lesson_conflict_pairs(lessons)

    lines = ["", "## 投資lesson"]
    for les in lessons[:5]:
        symbol_part = f"[{les.get('symbol')}] " if les.get("symbol") else ""
        trigger = les.get("trigger", "")
        expected = les.get("expected_action", "")
        content = (les.get("content", "") or "")[:80]

        # KIK-570: Conflict annotation with detail
        conflict_mark = ""
        les_id = les.get("id", "")
        detail = conflict_map.get(les_id, "")
        if detail:
            conflict_mark = f"⚠️矛盾候補({detail}) "

        if trigger and expected:
            lines.append(f"- {conflict_mark}{symbol_part}{trigger} → {expected}")
        elif trigger:
            lines.append(f"- {conflict_mark}{symbol_part}トリガー: {trigger} / {content}")
        elif expected:
            lines.append(f"- {conflict_mark}{symbol_part}次回: {expected} / {content}")
        else:
            lines.append(f"- {conflict_mark}{symbol_part}{content}")
        date_str = les.get("date", "")
        if date_str:
            lines[-1] += f" ({date_str})"

    if conflict_map:
        lines.append("")
        lines.append("⚠️ 矛盾候補のlessonがあります。統合・更新を検討してください。")

    return "\n".join(lines)


def _find_lesson_conflict_pairs(lessons: list[dict]) -> dict[str, str]:
    """Find lesson IDs with contradictions using unified engine (KIK-570).

    Returns {lesson_id: conflict_detail} for annotated display.
    """
    if len(lessons) < 2:
        return {}
    try:
        from src.data.lesson_conflict import find_conflict_pairs
        return find_conflict_pairs(lessons)
    except ImportError:
        return {}
