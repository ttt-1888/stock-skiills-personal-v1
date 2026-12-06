"""Detect action items for local display without persistent graph storage."""

from __future__ import annotations

from src.core.action_item_detector import detect_action_items


def process_action_items(
    suggestions: list[dict],
    health_data: dict | None = None,
    context: dict | None = None,
) -> list[dict]:
    """Detect and deduplicate action items within the supplied inputs."""
    try:
        items = detect_action_items(suggestions, health_data, context)
        return [
            {"action_id": item.get("action_id", ""),
             "title": item.get("title", ""),
             "symbol": item.get("symbol", "")}
            for item in items
        ]
    except Exception:
        return []
