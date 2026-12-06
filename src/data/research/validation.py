"""Validation for structured market-research handoffs."""

from datetime import date, datetime
from urllib.parse import urlparse


PRODUCT_TYPES = {"listed_stock", "etf", "reit", "investment_trust"}
IDENTITY_STATES = {"confirmed", "provisional"}
CLAIM_TYPES = {"fact", "opinion", "unverified"}
NISA_STATES = {"eligible", "unverified"}


def _required_text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value.strip()


def _validate_date(value, field, required=False):
    if value in (None, "") and not required:
        return
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field} must be an ISO date (YYYY-MM-DD)") from exc


def validate_sources(sources):
    """Validate report sources and return the set of their identifiers."""
    if not isinstance(sources, list):
        raise ValueError("sources must be a list")
    identifiers = set()
    for source in sources:
        if not isinstance(source, dict):
            raise ValueError("each source must be an object")
        source_id = _required_text(source.get("id"), "source.id")
        if source_id in identifiers:
            raise ValueError(f"duplicate source id: {source_id}")
        identifiers.add(source_id)
        _required_text(source.get("title"), f"source {source_id}.title")
        parsed = urlparse(_required_text(source.get("url"), f"source {source_id}.url"))
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError(f"source {source_id}.url must be an absolute HTTP(S) URL")
        _validate_date(source.get("published_at"), f"source {source_id}.published_at")
        _validate_date(source.get("accessed_at"), f"source {source_id}.accessed_at", required=True)
    return identifiers


def validate_claims(claims, source_ids):
    """Require every factual assertion to cite a known source."""
    if not isinstance(claims, list) or not claims:
        raise ValueError("claims must be a non-empty list")
    claim_ids = set()
    for claim in claims:
        if not isinstance(claim, dict):
            raise ValueError("each claim must be an object")
        claim_id = _required_text(claim.get("id"), "claim.id")
        if claim_id in claim_ids:
            raise ValueError(f"duplicate claim id: {claim_id}")
        claim_ids.add(claim_id)
        _required_text(claim.get("text"), f"claim {claim_id}.text")
        claim_type = claim.get("type")
        if claim_type not in CLAIM_TYPES:
            raise ValueError(f"claim {claim_id}.type must be one of {sorted(CLAIM_TYPES)}")
        refs = claim.get("source_ids", [])
        if not isinstance(refs, list) or any(ref not in source_ids for ref in refs):
            raise ValueError(f"claim {claim_id} references an unknown source")
        if claim_type == "fact" and not refs:
            raise ValueError(f"claim {claim_id} requires at least one source")
        if claim_type == "opinion" and not refs:
            raise ValueError(f"claim {claim_id} requires at least one supporting source")
        if claim_type == "unverified":
            _required_text(claim.get("reason"), f"claim {claim_id}.reason")
    return claim_ids


def validate_product(product):
    """Validate a public investment product identity."""
    if not isinstance(product, dict):
        raise ValueError("product must be an object")
    product_type = product.get("type")
    if product_type not in PRODUCT_TYPES:
        raise ValueError(f"product.type must be one of {sorted(PRODUCT_TYPES)}")
    identity = product.get("identity_status", "confirmed")
    if identity not in IDENTITY_STATES:
        raise ValueError("product.identity_status must be confirmed or provisional")
    if product.get("nisa_status", "unverified") not in NISA_STATES:
        raise ValueError(f"product.nisa_status must be one of {sorted(NISA_STATES)}")
    _required_text(product.get("name"), "product.name")
    if product_type in {"listed_stock", "etf", "reit"}:
        _required_text(product.get("market"), "product.market")
        _required_text(product.get("symbol"), "product.symbol")
    elif identity == "confirmed":
        _required_text(product.get("official_id"), "confirmed investment_trust.official_id")
    return identity


def validate_discovery(payload):
    """Validate a discovery result, including zero-result searches."""
    if not isinstance(payload, dict):
        raise ValueError("discovery payload must be an object")
    _required_text(payload.get("query"), "query")
    candidates = payload.get("candidates")
    if not isinstance(candidates, list) or len(candidates) > 10:
        raise ValueError("candidates must be a list of at most 10 items")
    sources = validate_sources(payload.get("sources", []))
    for index, candidate in enumerate(candidates):
        validate_product(candidate)
        refs = candidate.get("source_ids", [])
        if not isinstance(refs, list) or any(ref not in sources for ref in refs):
            raise ValueError(f"candidate {index + 1} references an unknown source")
        if not refs:
            raise ValueError(f"candidate {index + 1} requires at least one source")
    if not candidates:
        _required_text(payload.get("result_summary"), "result_summary for zero-result search")
    return payload


def validate_report(payload):
    """Validate a deep-dive or numeric report payload."""
    if not isinstance(payload, dict):
        raise ValueError("report payload must be an object")
    validate_product(payload.get("product"))
    _required_text(payload.get("title"), "title")
    _validate_date(payload.get("analysis_date"), "analysis_date", required=True)
    source_ids = validate_sources(payload.get("sources", []))
    claim_ids = validate_claims(payload.get("claims"), source_ids)
    for field in ("strengths", "risks", "competition", "unknowns"):
        values = payload.get(field, [])
        if not isinstance(values, list):
            raise ValueError(f"{field} must be a list")
        for item in values:
            if item not in claim_ids:
                raise ValueError(f"{field} entries must reference a known claim id")
    numeric = payload.get("numeric_data")
    if numeric is not None:
        if not isinstance(numeric, dict):
            raise ValueError("numeric_data must be an object")
        for field in ("provider", "url", "retrieved_at"):
            _required_text(numeric.get(field), f"numeric_data.{field}")
        try:
            timestamp = numeric["retrieved_at"].replace("Z", "+00:00")
            if "T" not in timestamp:
                raise ValueError("time component is missing")
            datetime.fromisoformat(timestamp)
        except ValueError as exc:
            raise ValueError("numeric_data.retrieved_at must be an ISO timestamp") from exc
        if not isinstance(numeric.get("values", {}), dict):
            raise ValueError("numeric_data.values must be an object")
        if numeric.get("calculated") is not None and not isinstance(numeric["calculated"], dict):
            raise ValueError("numeric_data.calculated must be an object")
        parsed = urlparse(numeric["url"])
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("numeric_data.url must be an absolute HTTP(S) URL")
    if payload.get("claim_ids") is not None and set(payload["claim_ids"]) != claim_ids:
        raise ValueError("claim_ids must match the claims in the report")
    return payload
