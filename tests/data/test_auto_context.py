"""Tests for local context formatting, symbol and lesson helpers."""

from datetime import date, datetime, timedelta
from unittest.mock import MagicMock, patch

import pytest

from src.data.context.auto_context import (
    _action_directive,
    _best_freshness,
    _days_since,
    _extract_symbol,
    _format_context,
    _format_lesson_section,
    _format_market_context,
    _fresh_hours,
    _has_bought_not_sold,
    _has_concern_notes,
    _has_exit_alert,
    _has_recent_research,
    _hours_since,
    _is_market_query,
    _is_portfolio_query,
    _load_lessons,
    _recent_hours,
    _recommend_skill,
    _resolve_symbol,
    _screening_count,
    _thesis_needs_review,
    freshness_action,
    freshness_label,
)


# ===================================================================
# Symbol extraction tests
# ===================================================================

class TestExtractSymbol:
    def test_jp_ticker(self):
        assert _extract_symbol("7203.Tってどう？") == "7203.T"

    def test_us_ticker(self):
        assert _extract_symbol("AAPLを調べて") == "AAPL"

    def test_sg_ticker(self):
        assert _extract_symbol("D05.SIの状況は？") == "D05.SI"

    def test_no_symbol(self):
        assert _extract_symbol("トヨタの状況は？") is None

    def test_embedded_in_sentence(self):
        assert _extract_symbol("最近の7203.Tはどうなっている？") == "7203.T"


# ===================================================================
# Keyword detection tests
# ===================================================================

class TestKeywordDetection:
    def test_market_query_jp(self):
        assert _is_market_query("今日の相場は？") is True

    def test_market_query_en(self):
        assert _is_market_query("market overview") is True

    def test_market_query_negative(self):
        assert _is_market_query("トヨタってどう？") is False

    def test_portfolio_query_jp(self):
        assert _is_portfolio_query("ポートフォリオ大丈夫？") is True

    def test_portfolio_query_short(self):
        assert _is_portfolio_query("PF確認して") is True

    def test_portfolio_query_negative(self):
        assert _is_portfolio_query("AAPLを調べて") is False


# ===================================================================
# Graph state analysis helpers
# ===================================================================

class TestDaysSince:
    def test_today(self):
        assert _days_since(date.today().isoformat()) == 0

    def test_yesterday(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        assert _days_since(yesterday) == 1

    def test_invalid_date(self):
        assert _days_since("not-a-date") == 9999

    def test_none(self):
        assert _days_since(None) == 9999


class TestHasBoughtNotSold:
    def test_bought_only(self):
        history = {"trades": [{"type": "buy", "shares": 100}]}
        assert _has_bought_not_sold(history) is True

    def test_bought_and_sold_equal(self):
        history = {"trades": [
            {"type": "buy", "shares": 100},
            {"type": "sell", "shares": 100},
        ]}
        assert _has_bought_not_sold(history) is False

    def test_no_trades(self):
        assert _has_bought_not_sold({}) is False
        assert _has_bought_not_sold({"trades": []}) is False

    def test_multiple_buys_partial_sell(self):
        history = {"trades": [
            {"type": "buy", "shares": 100},
            {"type": "buy", "shares": 200},
            {"type": "sell", "shares": 100},
        ]}
        assert _has_bought_not_sold(history) is True


class TestScreeningCount:
    def test_zero(self):
        assert _screening_count({}) == 0
        assert _screening_count({"screens": []}) == 0

    def test_multiple(self):
        history = {"screens": [
            {"date": "2026-01-01"},
            {"date": "2026-01-15"},
            {"date": "2026-02-01"},
        ]}
        assert _screening_count(history) == 3


class TestHasRecentResearch:
    def test_recent(self):
        today = date.today().isoformat()
        history = {"researches": [{"date": today, "research_type": "stock"}]}
        assert _has_recent_research(history, 7) is True

    def test_old(self):
        old_date = (date.today() - timedelta(days=30)).isoformat()
        history = {"researches": [{"date": old_date}]}
        assert _has_recent_research(history, 7) is False

    def test_empty(self):
        assert _has_recent_research({}, 7) is False


class TestHasExitAlert:
    def test_no_health_checks(self):
        assert _has_exit_alert({}) is False
        assert _has_exit_alert({"health_checks": []}) is False

    def test_health_check_with_recent_lesson(self):
        today = date.today().isoformat()
        history = {
            "health_checks": [{"date": today}],
            "notes": [{"type": "lesson", "date": today}],
        }
        assert _has_exit_alert(history) is True

    def test_health_check_without_lesson(self):
        today = date.today().isoformat()
        history = {
            "health_checks": [{"date": today}],
            "notes": [],
        }
        assert _has_exit_alert(history) is False


class TestThesisNeedsReview:
    def test_old_thesis(self):
        old_date = (date.today() - timedelta(days=100)).isoformat()
        history = {"notes": [{"type": "thesis", "date": old_date}]}
        assert _thesis_needs_review(history, 90) is True

    def test_recent_thesis(self):
        recent_date = (date.today() - timedelta(days=30)).isoformat()
        history = {"notes": [{"type": "thesis", "date": recent_date}]}
        assert _thesis_needs_review(history, 90) is False

    def test_no_thesis(self):
        history = {"notes": [{"type": "observation", "date": "2026-01-01"}]}
        assert _thesis_needs_review(history, 90) is False


class TestHasConcernNotes:
    def test_has_concern(self):
        history = {"notes": [{"type": "concern", "content": "PER低すぎ"}]}
        assert _has_concern_notes(history) is True

    def test_no_concern(self):
        history = {"notes": [{"type": "thesis"}]}
        assert _has_concern_notes(history) is False

    def test_empty(self):
        assert _has_concern_notes({}) is False


# ===================================================================
# Skill recommendation tests
# ===================================================================

class TestRecommendSkill:
    def test_holding_stock(self):
        """保有銘柄 → health 推奨"""
        history = {"trades": [{"type": "buy", "shares": 100}]}
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "health"
        assert rel == "保有"

    def test_holding_with_old_thesis(self):
        """保有 + テーゼ3ヶ月経過 → health + レビュー促し"""
        old_date = (date.today() - timedelta(days=100)).isoformat()
        history = {
            "trades": [{"type": "buy", "shares": 100}],
            "notes": [{"type": "thesis", "date": old_date}],
        }
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "health"
        assert "レビュー" in reason

    def test_exit_alert(self):
        """EXIT判定 → screen_alternative"""
        today = date.today().isoformat()
        history = {
            "health_checks": [{"date": today}],
            "notes": [{"type": "lesson", "date": today}],
        }
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "screen_alternative"

    def test_bookmarked(self):
        """ウォッチ中 → report"""
        history = {}
        skill, reason, rel = _recommend_skill(history, True)
        assert skill == "report"
        assert rel == "ウォッチ中"

    def test_frequent_screening(self):
        """3回以上スクリーニング → report + 注目"""
        history = {"screens": [
            {"date": "2026-01-01"},
            {"date": "2026-01-15"},
            {"date": "2026-02-01"},
        ]}
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "report"
        assert rel == "注目"

    def test_recent_research(self):
        """直近リサーチ済み → report_diff"""
        today = date.today().isoformat()
        history = {"researches": [{"date": today}]}
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "report_diff"
        assert rel == "リサーチ済"

    def test_concern_notes(self):
        """懸念メモあり → report"""
        history = {"notes": [{"type": "concern"}]}
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "report"
        assert rel == "懸念あり"

    def test_known_stock(self):
        """過去データあり → report"""
        history = {"reports": [{"date": "2026-01-01"}]}
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "report"
        assert rel == "既知"

    def test_unknown_stock(self):
        """未知の銘柄 → report"""
        history = {}
        skill, reason, rel = _recommend_skill(history, False)
        assert skill == "report"
        assert rel == "未知"

    def test_is_held_parameter(self):
        """KIK-414: is_held=True → health (even with no trade history)"""
        history = {}
        skill, reason, rel = _recommend_skill(history, False, is_held=True)
        assert skill == "health"
        assert rel == "保有"

    def test_is_held_with_old_thesis(self):
        """KIK-414: is_held=True + old thesis → health + review"""
        from datetime import date, timedelta
        old_date = (date.today() - timedelta(days=100)).isoformat()
        history = {"notes": [{"type": "thesis", "date": old_date}]}
        skill, reason, rel = _recommend_skill(history, False, is_held=True)
        assert skill == "health"
        assert "レビュー" in reason


# ===================================================================
# KIK-427: Freshness detection tests
# ===================================================================

class TestFreshHours:
    def test_default(self):
        with patch.dict("os.environ", {}, clear=True):
            assert _fresh_hours() == 24

    def test_custom_value(self):
        with patch.dict("os.environ", {"CONTEXT_FRESH_HOURS": "12"}):
            assert _fresh_hours() == 12

    def test_invalid_value(self):
        with patch.dict("os.environ", {"CONTEXT_FRESH_HOURS": "abc"}):
            assert _fresh_hours() == 24

    def test_empty_string(self):
        with patch.dict("os.environ", {"CONTEXT_FRESH_HOURS": ""}):
            assert _fresh_hours() == 24


class TestRecentHours:
    def test_default(self):
        with patch.dict("os.environ", {}, clear=True):
            assert _recent_hours() == 168

    def test_custom_value(self):
        with patch.dict("os.environ", {"CONTEXT_RECENT_HOURS": "72"}):
            assert _recent_hours() == 72

    def test_invalid_value(self):
        with patch.dict("os.environ", {"CONTEXT_RECENT_HOURS": "xyz"}):
            assert _recent_hours() == 168


class TestHoursSince:
    def test_today(self):
        today = date.today().isoformat()
        h = _hours_since(today)
        assert 0 <= h < 25  # within today

    def test_yesterday(self):
        yesterday = (date.today() - timedelta(days=1)).isoformat()
        h = _hours_since(yesterday)
        assert 23 < h < 49

    def test_invalid_date(self):
        assert _hours_since("not-a-date") == 999999

    def test_none(self):
        assert _hours_since(None) == 999999

    def test_empty_string(self):
        assert _hours_since("") == 999999


class TestFreshnessLabel:
    def test_fresh(self):
        """今日のデータ → FRESH"""
        today = date.today().isoformat()
        assert freshness_label(today) == "FRESH"

    def test_recent(self):
        """3日前のデータ → RECENT"""
        three_days_ago = (date.today() - timedelta(days=3)).isoformat()
        assert freshness_label(three_days_ago) == "RECENT"

    def test_stale(self):
        """30日前のデータ → STALE"""
        old_date = (date.today() - timedelta(days=30)).isoformat()
        assert freshness_label(old_date) == "STALE"

    def test_none_date(self):
        """空文字列 → NONE"""
        assert freshness_label("") == "NONE"
        assert freshness_label(None) == "NONE"

    def test_custom_thresholds(self):
        """環境変数で閾値をカスタマイズ"""
        two_days_ago = (date.today() - timedelta(days=2)).isoformat()
        # Default: 24h fresh → 2 days ago is RECENT
        assert freshness_label(two_days_ago) == "RECENT"
        # Custom: 72h fresh → 2 days ago is FRESH
        with patch.dict("os.environ", {"CONTEXT_FRESH_HOURS": "72"}):
            assert freshness_label(two_days_ago) == "FRESH"

    def test_boundary_stale(self):
        """ちょうど7日+1日前 → STALE"""
        eight_days_ago = (date.today() - timedelta(days=8)).isoformat()
        assert freshness_label(eight_days_ago) == "STALE"


class TestFreshnessAction:
    def test_fresh(self):
        assert freshness_action("FRESH") == "コンテキスト利用"

    def test_recent(self):
        assert freshness_action("RECENT") == "差分モード推奨"

    def test_stale(self):
        assert freshness_action("STALE") == "フル再取得推奨"

    def test_none(self):
        assert freshness_action("NONE") == "新規取得"

    def test_unknown(self):
        assert freshness_action("UNKNOWN") == "新規取得"


# ===================================================================
# KIK-428: Action directive tests
# ===================================================================

class TestActionDirective:
    def test_fresh(self):
        d = _action_directive("FRESH")
        assert "⛔" in d
        assert "スキル実行不要" in d

    def test_recent(self):
        d = _action_directive("RECENT")
        assert "⚡" in d
        assert "差分モード" in d

    def test_stale(self):
        d = _action_directive("STALE")
        assert "🔄" in d
        assert "フル再取得" in d

    def test_none(self):
        d = _action_directive("NONE")
        assert "🆕" in d
        assert "スキルを実行" in d

    def test_unknown_falls_back_to_none(self):
        d = _action_directive("UNKNOWN")
        assert "🆕" in d


class TestBestFreshness:
    def test_empty(self):
        assert _best_freshness([]) == "NONE"

    def test_single(self):
        assert _best_freshness(["STALE"]) == "STALE"

    def test_fresh_wins(self):
        assert _best_freshness(["STALE", "FRESH", "RECENT"]) == "FRESH"

    def test_recent_over_stale(self):
        assert _best_freshness(["STALE", "RECENT"]) == "RECENT"

    def test_all_none(self):
        assert _best_freshness(["NONE", "NONE"]) == "NONE"


# ===================================================================
# Context formatting tests
# ===================================================================

class TestFormatContext:
    def test_with_data(self):
        """履歴あり → screens/reports/trades + 鮮度ラベルが含まれる"""
        today = date.today().isoformat()
        history = {
            "screens": [{"date": today, "preset": "alpha", "region": "jp"}],
            "reports": [{"date": today, "score": 75, "verdict": "割安"}],
            "trades": [{"date": today, "type": "buy", "shares": 100, "price": 2850}],
            "health_checks": [],
            "notes": [],
            "themes": ["EV", "自動車"],
            "researches": [],
        }
        md = _format_context("7203.T", history, "health", "保有", "保有")
        assert "7203.T" in md
        assert "alpha" in md
        assert "スコア 75" in md
        assert "購入" in md
        assert "EV" in md
        # KIK-427: freshness labels
        assert "[FRESH]" in md
        assert "鮮度サマリー" in md
        assert "コンテキスト利用" in md
        # KIK-428: action directive at the top
        assert md.startswith("⛔ FRESH")
        assert "スキル実行不要" in md

    def test_empty_history(self):
        """空の履歴 → 過去データなし + NONE directive"""
        history = {}
        md = _format_context("AAPL", history, "report", "未知", "未知")
        assert "AAPL" in md
        assert "過去データなし" in md
        # No freshness summary when no data
        assert "鮮度サマリー" not in md
        # KIK-428: NONE directive
        assert md.startswith("🆕 NONE")
        assert "スキルを実行" in md

    def test_notes_truncated(self):
        """長いメモ → 50文字に切り詰め"""
        history = {"notes": [{"type": "thesis", "content": "A" * 100}]}
        md = _format_context("7203.T", history, "report", "既知", "既知")
        assert "A" * 50 in md
        assert "A" * 51 not in md

    def test_stale_data_shows_stale_label(self):
        """古いデータ → [STALE] ラベル + フル再取得推奨 + STALE directive"""
        old_date = (date.today() - timedelta(days=30)).isoformat()
        history = {
            "reports": [{"date": old_date, "score": 50, "verdict": "適正"}],
        }
        md = _format_context("7203.T", history, "report", "既知", "既知")
        assert "[STALE]" in md
        assert "フル再取得推奨" in md
        # KIK-428: STALE directive
        assert md.startswith("🔄 STALE")

    def test_recent_data_shows_recent_label(self):
        """3日前のデータ → [RECENT] ラベル + 差分モード推奨 + RECENT directive"""
        recent_date = (date.today() - timedelta(days=3)).isoformat()
        history = {
            "researches": [{"date": recent_date, "research_type": "stock",
                            "summary": "test"}],
        }
        md = _format_context("7203.T", history, "report", "既知", "既知")
        assert "[RECENT]" in md
        assert "差分モード推奨" in md
        # KIK-428: RECENT directive
        assert md.startswith("⚡ RECENT")


class TestFormatMarketContext:
    def test_basic(self):
        today = date.today().isoformat()
        mc = {
            "date": today,
            "indices": [
                {"name": "日経225", "price": 38500},
                {"name": "S&P 500", "price": 5200},
            ],
        }
        md = _format_market_context(mc)
        assert "市況コンテキスト" in md
        assert "日経225" in md
        assert "38500" in md
        # KIK-427: freshness label
        assert "[FRESH]" in md
        assert "コンテキスト利用" in md
        # KIK-428: action directive at the top
        assert md.startswith("⛔ FRESH")
        assert "スキル実行不要" in md

    def test_empty_indices(self):
        mc = {"date": "2026-02-17", "indices": []}
        md = _format_market_context(mc)
        assert "2026-02-17" in md

    def test_stale_market_context(self):
        """古い市況データ → [STALE] + STALE directive"""
        old_date = (date.today() - timedelta(days=30)).isoformat()
        mc = {"date": old_date, "indices": []}
        md = _format_market_context(mc)
        assert "[STALE]" in md
        assert "フル再取得推奨" in md
        # KIK-428: STALE directive
        assert md.startswith("🔄 STALE")


# ===================================================================
# Resolve symbol (with Neo4j mock)
# ===================================================================



# ===================================================================
# Check bookmarked (with Neo4j mock)
# ===================================================================



# ===================================================================
# get_context integration tests (all mocked)
# ===================================================================



# ===================================================================
# KIK-420: Vector search helper tests
# ===================================================================












# ===================================================================
# KIK-534: Investment lesson context tests
# ===================================================================

class TestFormatLessonSection:
    """Tests for _format_lesson_section()."""

    def test_empty_lessons(self):
        """lesson が空 → 空文字列."""
        assert _format_lesson_section([]) == ""

    def test_lesson_with_trigger_and_expected_action(self):
        """trigger + expected_action → 矢印で表示."""
        lessons = [{
            "symbol": "7203.T",
            "trigger": "RSI70超で購入",
            "expected_action": "RSI70超では買わない",
            "content": "高値掴みした",
            "date": "2026-02-15",
        }]
        md = _format_lesson_section(lessons)
        assert "## 投資lesson" in md
        assert "[7203.T]" in md
        assert "RSI70超で購入" in md
        assert "→" in md
        assert "RSI70超では買わない" in md
        assert "2026-02-15" in md

    def test_lesson_with_trigger_only(self):
        """trigger のみ."""
        lessons = [{
            "trigger": "モメンタムに飛びついた",
            "content": "損切り",
            "date": "2026-02-10",
        }]
        md = _format_lesson_section(lessons)
        assert "トリガー: モメンタムに飛びついた" in md
        assert "損切り" in md

    def test_lesson_with_expected_action_only(self):
        """expected_action のみ."""
        lessons = [{
            "expected_action": "出来高確認してから入る",
            "content": "反省",
            "date": "2026-02-10",
        }]
        md = _format_lesson_section(lessons)
        assert "次回: 出来高確認してから入る" in md

    def test_lesson_without_extra_fields(self):
        """trigger/expected_action なし → content のみ."""
        lessons = [{
            "symbol": "AAPL",
            "content": "Don't chase momentum",
            "date": "2026-01-01",
        }]
        md = _format_lesson_section(lessons)
        assert "## 投資lesson" in md
        assert "[AAPL]" in md
        assert "Don't chase momentum" in md

    def test_max_5_lessons(self):
        """最大5件に制限."""
        lessons = [
            {"content": f"lesson {i}", "date": f"2026-02-{i:02d}"}
            for i in range(1, 8)
        ]
        md = _format_lesson_section(lessons)
        assert "lesson 5" in md
        assert "lesson 6" not in md

    def test_no_symbol_no_bracket(self):
        """symbol なし → ブラケットなし."""
        lessons = [{"content": "General lesson", "date": "2026-01-01"}]
        md = _format_lesson_section(lessons)
        assert "[]" not in md
        assert "General lesson" in md


class TestLoadLessons:
    """Tests for _load_lessons()."""

    @patch("src.data.context.auto_context.note_manager")
    def test_load_lessons_returns_list(self, mock_nm):
        """lesson をロードしてリストを返す."""
        mock_nm.load_notes.return_value = [{
            "symbol": "7203.T", "type": "lesson",
            "content": "test lesson",
            "trigger": "bought high",
            "expected_action": "wait for dip",
            "date": "2026-02-28",
        }]
        result = _load_lessons("7203.T")
        assert len(result) == 1
        assert result[0]["trigger"] == "bought high"
        mock_nm.load_notes.assert_called_once_with(note_type="lesson", symbol="7203.T")

    @patch("src.data.context.auto_context.note_manager")
    def test_load_lessons_propagates_errors(self, mock_nm):
        mock_nm.load_notes.side_effect = OSError("read failed")
        with pytest.raises(OSError, match="read failed"):
            _load_lessons()
