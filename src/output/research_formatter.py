"""Markdown renderers for saved market-research records."""


def _source_line(source):
    dates = []
    if source.get("published_at"):
        dates.append(f"公開日: {source['published_at']}")
    dates.append(f"確認日: {source['accessed_at']}")
    return f"- [{source['id']}] [{source['title']}]({source['url']}) ({', '.join(dates)})"


def render_discovery(payload, record_id):
    """Render a cited candidate-search record."""
    lines = [
        f"# 候補探索: {payload['query']}",
        "",
        f"- 記録ID: `{record_id}`",
        f"- 探索日: {payload.get('searched_at', '記録時点')}",
        f"- 候補数: {len(payload['candidates'])}",
    ]
    for key in ("region", "preset", "sector", "theme"):
        if payload.get(key):
            lines.append(f"- {key}: {payload[key]}")
    lines.extend(["", "## 結果"])
    if not payload["candidates"]:
        lines.append(payload["result_summary"])
    else:
        for index, candidate in enumerate(payload["candidates"], 1):
            ident = candidate.get("official_id") or candidate.get("symbol") or "未確定"
            lines.extend([
                f"### {index}. {candidate['name']} ({ident})",
                f"- 種別: {candidate['type']}",
                f"- 業界・テーマ: {candidate.get('industry', '未確認')}",
                f"- 識別状態: {candidate.get('identity_status', 'confirmed')}",
                f"- NISA成長投資枠: {candidate.get('nisa_status', 'unverified')}",
                f"- 根拠: {', '.join(f'[{ref}]' for ref in candidate['source_ids'])}",
            ])
    lines.extend(["", "## 出典"])
    lines.extend(_source_line(source) for source in payload.get("sources", []))
    lines.extend([
        "",
        "> 候補の選定は調査時点の情報に基づくもので、投資推奨や証券会社での取扱い確認ではありません。",
    ])
    return "\n".join(lines) + "\n"


def render_report(payload, record_id):
    """Render claims with citations and separate opinions from unknowns."""
    product = payload["product"]
    identifier = product.get("official_id") or product.get("symbol") or "ID未確定"
    lines = [
        f"# {payload['title']}",
        "",
        f"- 記録ID: `{record_id}`",
        f"- 商品: {product['name']} ({identifier})",
        f"- 商品種別: {product['type']}",
        f"- 調査日: {payload['analysis_date']}",
        f"- 商品識別: {product.get('identity_status', 'confirmed')}",
        f"- NISA成長投資枠: {product.get('nisa_status', 'unverified')}",
    ]
    numeric = payload.get("numeric_data")
    if numeric:
        lines.extend([
            "",
            "## 数値データ",
            f"- 提供元: [{numeric['provider']}]({numeric['url']})",
            f"- 取得日時: {numeric['retrieved_at']}",
        ])
        for field, value in (numeric.get("values") or {}).items():
            lines.append(f"- {field}: {value}")
        if numeric.get("calculated"):
            lines.extend(["", "### アプリ内の算出値"])
            for field, value in numeric["calculated"].items():
                lines.append(f"- {field}: {value}")
    claim_types = (
        ("fact", "確認できた事実"),
        ("opinion", "分析・見解"),
        ("unverified", "未確認事項"),
    )
    for claim_type, heading in claim_types:
        lines.extend(["", f"## {heading}"])
        claims = [claim for claim in payload["claims"] if claim["type"] == claim_type]
        if not claims:
            lines.append("- 該当なし")
        for claim in claims:
            refs = " ".join(f"[{ref}]" for ref in claim.get("source_ids", []))
            reason = f"（理由: {claim['reason']}）" if claim_type == "unverified" else ""
            lines.append(f"- {claim['text']}{reason} {refs}".rstrip())
    for field, heading in (
        ("strengths", "強み"),
        ("risks", "リスク・懸念"),
        ("competition", "競合・比較"),
        ("unknowns", "追加確認事項"),
    ):
        lines.extend(["", f"## {heading}"])
        selected = payload.get(field, [])
        if not selected:
            lines.append("- 該当なし")
        else:
            claims_by_id = {claim["id"]: claim for claim in payload["claims"]}
            for claim_id in selected:
                claim = claims_by_id[claim_id]
                refs = " ".join(f"[{ref}]" for ref in claim.get("source_ids", []))
                lines.append(f"- {claim['text']} {refs}".rstrip())
    lines.extend(["", "## 出典"])
    lines.extend(_source_line(source) for source in payload.get("sources", []))
    lines.extend([
        "",
        "> 情報は調査日時点のものです。NISA制度上の適格性と証券会社での取扱いは別途確認してください。",
    ])
    return "\n".join(lines) + "\n"
