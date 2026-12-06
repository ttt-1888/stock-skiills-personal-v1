"""Health formatter theme section tests."""


class TestHealthFormatterThemeSection:
    def _make_health_data(self, theme_exposure=None):
        pos = {
            "symbol": "NVDA",
            "name": "NVIDIA",
            "pnl_pct": 10,
            "trend_health": {"trend": "up", "rsi": 55},
            "change_quality": {
                "quality": "good",
                "score": 70,
                "quality_label": "良好",
            },
            "alert": {
                "level": "none",
                "emoji": "",
                "label": "なし",
                "reasons": [],
            },
            "long_term": {"label": "適格", "emoji": ""},
            "value_trap": {},
            "shareholder_return": {},
            "return_stability": {},
            "contrarian": None,
            "is_small_cap": False,
            "size_class": "大型",
        }
        return {
            "positions": [pos],
            "stock_positions": [pos],
            "etf_positions": [],
            "alerts": [],
            "summary": {
                "total": 1,
                "healthy": 1,
                "early_warning": 0,
                "caution": 0,
                "exit": 0,
            },
            "small_cap_allocation": None,
            "community_concentration": None,
            "theme_exposure": theme_exposure,
        }

    def test_theme_section_rendered(self):
        from src.output.health_formatter import format_health_check

        theme_exposure = {
            "pf_themes": {
                "AI": {"symbols": ["NVDA"], "weight": 0.5},
                "Semiconductor": {"symbols": ["NVDA"], "weight": 0.5},
            },
            "trending_themes": [
                {"theme": "AI", "stock_count": 15},
                {"theme": "Defense", "stock_count": 8},
            ],
            "overlap": ["AI"],
            "gap": [{"theme": "Defense", "stock_count": 8}],
        }
        output = format_health_check(self._make_health_data(theme_exposure))
        assert "テーマ構成分析" in output
        assert "PFテーマ構成" in output
        assert "AI" in output
        assert "50.0%" in output
        assert "テーマギャップ" in output
        assert "Defense" in output
        assert "PFに該当銘柄なし" in output

    def test_no_theme_section_when_none(self):
        from src.output.health_formatter import format_health_check

        output = format_health_check(self._make_health_data(None))
        assert "テーマ構成分析" not in output

    def test_no_theme_section_when_empty(self):
        from src.output.health_formatter import format_health_check

        theme_exposure = {
            "pf_themes": {},
            "trending_themes": [],
            "overlap": [],
            "gap": [],
        }
        output = format_health_check(self._make_health_data(theme_exposure))
        assert "テーマ構成分析" not in output

    def test_no_gap_section_when_no_gap(self):
        from src.output.health_formatter import format_health_check

        theme_exposure = {
            "pf_themes": {"AI": {"symbols": ["NVDA"], "weight": 0.5}},
            "trending_themes": [{"theme": "AI", "stock_count": 10}],
            "overlap": ["AI"],
            "gap": [],
        }
        output = format_health_check(self._make_health_data(theme_exposure))
        assert "PFテーマ構成" in output
        assert "テーマギャップ" not in output
