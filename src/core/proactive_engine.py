"""Local, rule-based follow-up suggestions from execution results."""

from __future__ import annotations

_CONTEXT_PATTERNS: dict[str, dict] = {
    "energy": {
        "keywords": ["エネルギー", "原油", "石油", "天然ガス", "energy", "oil"],
        "emoji": "\u26a1",
        "title": "エネルギーセクターの確認",
        "command_hint": "screen-stocks --sector Energy",
    },
    "tech_weak": {
        "keywords": ["テック軟調", "ハイテク下落", "テクノロジー下落", "tech decline"],
        "emoji": "\U0001f4c9",
        "title": "テック銘柄のリスク確認",
        "command_hint": "stress-test --scenario テック暴落",
    },
    "gold": {
        "keywords": ["金急騰", "金価格", "ゴールド", "gold"],
        "emoji": "\U0001f947",
        "title": "コモディティ関連の影響確認",
        "command_hint": "stress-test",
    },
    "rate": {
        "keywords": ["利上げ", "金利上昇", "rate hike", "利下げ", "金利低下"],
        "emoji": "\U0001f3e6",
        "title": "金利変動のPF影響確認",
        "command_hint": "stress-test --scenario 日銀利上げ",
    },
    "earnings": {
        "keywords": ["決算", "好決算", "悪決算", "earnings", "上方修正", "下方修正"],
        "emoji": "\U0001f4ca",
        "title": "決算関連銘柄のフォローアップ",
        "command_hint": "stock-report",
    },
    "health_warning": {
        "keywords": ["警戒", "EXIT", "損切り", "バリュートラップ", "デッドクロス"],
        "emoji": "\U0001f6a8",
        "title": "警戒銘柄の対応検討",
        "command_hint": "screen-stocks --preset alpha",
    },
    "screening_result": {
        "keywords": ["スクリーニング完了", "銘柄発見", "上位ランクイン"],
        "emoji": "\U0001f50d",
        "title": "上位銘柄の詳細分析",
        "command_hint": "stock-report",
    },
}



class ProactiveEngine:
    """Generate follow-up suggestions without external services."""

    def get_suggestions(
        self, context: str = "", symbol: str = "", sector: str = "",
    ) -> list[dict]:
        """Return suggestions based on the provided execution context."""
        return self._check_context_triggers(context)

    def _check_context_triggers(self, context: str = "") -> list[dict]:
        """Generate suggestions based on execution result context."""
        if not context:
            return []
        out: list[dict] = []
        context_lower = context.lower()
        for _key, pattern in _CONTEXT_PATTERNS.items():
            if any(kw.lower() in context_lower for kw in pattern["keywords"]):
                out.append({
                    "emoji": pattern["emoji"],
                    "title": pattern["title"],
                    "reason": f"実行結果に関連: {context[:60]}",
                    "command_hint": pattern["command_hint"],
                    "urgency": "low",
                })
        return out[:2]


def get_suggestions(
    context: str = "", symbol: str = "", sector: str = "",
) -> list[dict]:
    """Return local context-based suggestions."""
    return ProactiveEngine().get_suggestions(context=context, symbol=symbol, sector=sector)


def format_suggestions(suggestions: list[dict]) -> str:
    """Format suggestion list as markdown for display after skill output."""
    if not suggestions:
        return ""
    lines = [f"\n---\n💡 **次のアクション提案** ({len(suggestions)}件)\n"]
    for i, s in enumerate(suggestions, 1):
        emoji = s.get("emoji", "💡")
        title = s.get("title", "")
        reason = s.get("reason", "")
        cmd = s.get("command_hint", "")
        lines.append(f"{i}. {emoji} **{title}**")
        lines.append(f"   {reason}")
        if cmd:
            lines.append(f"   → `{cmd}` を実行してください")
        lines.append("")
    return "\n".join(lines)
