"""Tests for KIK-571 lesson community classification."""

import pytest

pytestmark = pytest.mark.no_auto_mock




class TestClassifyLesson:
    def test_bias_classification(self):
        from src.data.lesson_community import classify_lesson
        assert classify_lesson("AIの保守バイアスを割り引く", "バイアス") == "判断バイアス"

    def test_trade_rule_classification(self):
        from src.data.lesson_community import classify_lesson
        assert classify_lesson("ファンダ良好でも-15%で損切り", "損切りルール") == "売買ルール"

    def test_macro_classification(self):
        from src.data.lesson_community import classify_lesson
        assert classify_lesson("原油高ヘッジとしてETFローテーション", "") == "マクロ戦略"

    def test_unknown_classification(self):
        from src.data.lesson_community import classify_lesson
        assert classify_lesson("完全に関係ないテキスト", "") == "その他"

    def test_empty_input(self):
        from src.data.lesson_community import classify_lesson
        assert classify_lesson("", "") == "その他"

    def test_mixed_keywords(self):
        from src.data.lesson_community import classify_lesson
        # RSI is a sell rule keyword
        result = classify_lesson("RSI高い時のエントリー条件", "エントリールール")
        assert result == "売買ルール"


class TestInferThemeFromInput:
    def test_market_query(self):
        from src.data.lesson_community import infer_theme_from_input
        assert infer_theme_from_input("市況チェック") == "マクロ戦略"

    def test_health_query(self):
        from src.data.lesson_community import infer_theme_from_input
        assert infer_theme_from_input("ヘルスチェック") == "売買ルール"

    def test_bias_query(self):
        from src.data.lesson_community import infer_theme_from_input
        assert infer_theme_from_input("判断バイアスに注意") == "判断バイアス"

    def test_no_match(self):
        from src.data.lesson_community import infer_theme_from_input
        assert infer_theme_from_input("こんにちは") is None

    def test_empty(self):
        from src.data.lesson_community import infer_theme_from_input
        assert infer_theme_from_input("") is None






class TestSaveNoteIntegration:
    def test_lesson_gets_community(self, tmp_path):
        from src.data.note_manager import save_note

        note = save_note(
            note_type="lesson",
            content="損切りは-15%",
            trigger="ファンダ良好でも損切り",
            expected_action="-15%で撤退",
            base_dir=str(tmp_path),
        )
        assert note.get("_lesson_community") == "売買ルール"
