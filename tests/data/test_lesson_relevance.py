"""Tests for KIK-569 lesson relevance selection and community lessons."""

import pytest
from unittest.mock import MagicMock, patch

pytestmark = pytest.mark.no_auto_mock




# ===================================================================
# Phase 1: _select_relevant_lessons
# ===================================================================


class TestSelectRelevantLessons:
    def test_symbol_match_boosts_relevance(self):
        from src.data.context.auto_context import _select_relevant_lessons

        lessons = [
            {"trigger": "金利上昇", "expected_action": "債券売り", "symbol": "", "content": "金利注意"},
            {"trigger": "高値掴み", "expected_action": "RSI確認", "symbol": "NVDA", "content": ""},
            {"trigger": "パニック売り", "expected_action": "冷静に", "symbol": "", "content": ""},
        ]
        result = _select_relevant_lessons(lessons, "NVDAどう？")
        # NVDA lesson should be first due to symbol match
        assert result[0]["symbol"] == "NVDA"

    def test_trigger_keyword_match(self):
        from src.data.context.auto_context import _select_relevant_lessons

        lessons = [
            {"trigger": "金利上昇時", "expected_action": "債券比率下げ", "symbol": "", "content": ""},
            {"trigger": "RSI高値掴み", "expected_action": "買わない", "symbol": "", "content": ""},
        ]
        result = _select_relevant_lessons(lessons, "金利が上がってきたけど")
        assert "金利" in result[0]["trigger"]

    def test_limits_to_max_results(self):
        from src.data.context.auto_context import _select_relevant_lessons

        lessons = [{"trigger": f"trigger{i}", "expected_action": f"act{i}",
                     "symbol": "", "content": ""} for i in range(20)]
        result = _select_relevant_lessons(lessons, "test", max_results=5)
        assert len(result) == 5

    def test_empty_input_returns_top_n(self):
        from src.data.context.auto_context import _select_relevant_lessons

        lessons = [
            {"trigger": "a", "expected_action": "b", "symbol": "", "content": ""},
            {"trigger": "c", "expected_action": "d", "symbol": "", "content": ""},
        ]
        result = _select_relevant_lessons(lessons, "")
        assert len(result) == 2

    def test_empty_lessons(self):
        from src.data.context.auto_context import _select_relevant_lessons

        result = _select_relevant_lessons([], "test")
        assert result == []

    def test_no_trigger_still_works(self):
        from src.data.context.auto_context import _select_relevant_lessons

        lessons = [
            {"trigger": "", "expected_action": "", "symbol": "", "content": "NVDA関連の学び"},
        ]
        result = _select_relevant_lessons(lessons, "NVDAを調べて")
        assert len(result) == 1


# ===================================================================
# Phase 2: get_community_lessons
# ===================================================================




# ===================================================================
# Integration: _append_lessons with user_input
# ===================================================================


class TestAppendLessonsWithInput:
    def test_relevant_lesson_selected(self):
        """Lessons related to user input should be prioritized."""
        from src.data.context.auto_context import _select_relevant_lessons

        lessons = [
            {"id": "a", "trigger": "VIX上昇", "expected_action": "様子見", "symbol": "", "content": "", "date": "2026-03-01"},
            {"id": "b", "trigger": "高値掴み", "expected_action": "RSI確認", "symbol": "", "content": "", "date": "2026-03-15"},
            {"id": "c", "trigger": "金利上昇", "expected_action": "債券比率下げ", "symbol": "", "content": "", "date": "2026-03-10"},
        ]
        result = _select_relevant_lessons(lessons, "VIXが上がってきた")
        # VIX lesson should be first
        assert result[0]["trigger"] == "VIX上昇"
