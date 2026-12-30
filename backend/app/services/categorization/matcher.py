from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.models.categorization_rule import CategorizationRule
from app.models.category import Category
from app.services.categorization.catalog import MERCHANT_CATALOG
from app.services.categorization.confidence import HIGH_CONFIDENCE, MEDIUM_CONFIDENCE
from app.services.categorization.normalize import clean_description


@dataclass(frozen=True)
class CategorizationSuggestion:
    merchant_normalized: str | None
    category_id: object | None
    category_name: str | None
    source: str | None
    confidence: Decimal | None
    needs_review: bool
    warning: str | None


def _category_by_name(categories: list[Category]) -> dict[str, Category]:
    return {category.name: category for category in categories}


def _rule_matches(rule: CategorizationRule, merchant: str | None, description: str) -> bool:
    haystack = merchant if rule.match_field == "merchant" else description
    if not haystack:
        return False
    needle = clean_description(rule.pattern)
    target = clean_description(haystack)
    if rule.match_type == "exact":
        return target == needle
    if rule.match_type == "contains":
        return needle in target
    return False


def _catalog_hits(merchant: str | None, description: str) -> list[tuple[str, str]]:
    hits: list[tuple[str, str]] = []
    haystacks = [value for value in (merchant, description) if value]
    ranked = sorted(MERCHANT_CATALOG.items(), key=lambda item: len(item[0]), reverse=True)
    for key, category_name in ranked:
        needle = clean_description(key)
        if any(
            needle == clean_description(text) or needle in clean_description(text)
            for text in haystacks
        ):
            hits.append((key, category_name))
    return hits


def _operation_rule(description: str, amount: Decimal | None) -> tuple[str, str] | None:
    text = clean_description(description)
    salary_tokens = ("salaire", "salary", "paie ")
    if amount is not None and amount > 0 and any(token in text for token in salary_tokens):
        return "Salary", "operation_rule"
    interest_tokens = ("interet", "interest")
    if amount is not None and amount > 0 and any(token in text for token in interest_tokens):
        return "Interest", "operation_rule"
    if amount is not None and amount < 0 and any(
        token in text for token in ("commission", "cotisation", "frais bancaire", "bank fee")
    ):
        return "Fees", "operation_rule"
    if "virement" in text or text.startswith("vir "):
        return "Transfer", "operation_rule"
    return None


def suggest_category(
    *,
    description_original: str,
    merchant_normalized: str | None,
    amount: Decimal | None,
    categories: list[Category],
    rules: list[CategorizationRule],
    extraction_quality: str | None,
) -> CategorizationSuggestion:
    names = _category_by_name(categories)
    cleaned = clean_description(description_original)
    if extraction_quality in {"low", "ocr"}:
        return CategorizationSuggestion(
            merchant_normalized=merchant_normalized,
            category_id=None,
            category_name=None,
            source=None,
            confidence=None,
            needs_review=True,
            warning="Low extraction quality; category was not suggested",
        )

    matching_rules = [
        rule
        for rule in rules
        if rule.is_active and _rule_matches(rule, merchant_normalized, cleaned)
    ]
    if matching_rules:
        matching_rules.sort(key=lambda rule: (-rule.priority, -len(rule.pattern), str(rule.id)))
        top = matching_rules[0]
        tied = [
            rule
            for rule in matching_rules
            if rule.priority == top.priority and len(rule.pattern) == len(top.pattern)
        ]
        category_ids = {rule.category_id for rule in tied}
        if len(category_ids) > 1:
            return CategorizationSuggestion(
                merchant_normalized=merchant_normalized,
                category_id=None,
                category_name=None,
                source=None,
                confidence=None,
                needs_review=True,
                warning="Conflicting categorization rules",
            )
        category = next((item for item in categories if item.id == top.category_id), None)
        if category is None:
            return CategorizationSuggestion(
                merchant_normalized=merchant_normalized,
                category_id=None,
                category_name=None,
                source=None,
                confidence=None,
                needs_review=True,
                warning="Matching rule category is missing",
            )
        confidence = HIGH_CONFIDENCE if top.match_type == "exact" else MEDIUM_CONFIDENCE
        return CategorizationSuggestion(
            merchant_normalized=merchant_normalized,
            category_id=category.id,
            category_name=category.name,
            source="user_rule",
            confidence=confidence,
            needs_review=False,
            warning=None,
        )

    hits = _catalog_hits(merchant_normalized, cleaned)
    distinct_keys = {key for key, _ in hits}
    category_names = {name for _, name in hits}
    if len(distinct_keys) > 1 or len(category_names) > 1:
        return CategorizationSuggestion(
            merchant_normalized=merchant_normalized,
            category_id=None,
            category_name=None,
            source=None,
            confidence=None,
            needs_review=True,
            warning="Description matched more than one merchant",
        )
    if len(category_names) == 1:
        category_name = next(iter(category_names))
        category = names.get(category_name)
        if category is None:
            return CategorizationSuggestion(
                merchant_normalized=merchant_normalized,
                category_id=None,
                category_name=None,
                source=None,
                confidence=None,
                needs_review=True,
                warning=f"Category {category_name} is not available",
            )
        exact = merchant_normalized is not None and clean_description(merchant_normalized) in {
            clean_description(key) for key, _ in hits
        }
        return CategorizationSuggestion(
            merchant_normalized=merchant_normalized,
            category_id=category.id,
            category_name=category.name,
            source="merchant_catalog",
            confidence=HIGH_CONFIDENCE if exact else MEDIUM_CONFIDENCE,
            needs_review=False,
            warning=None,
        )

    operation = _operation_rule(description_original, amount)
    if operation is not None:
        category_name, source = operation
        category = names.get(category_name)
        if category is not None:
            return CategorizationSuggestion(
                merchant_normalized=merchant_normalized,
                category_id=category.id,
                category_name=category.name,
                source=source,
                confidence=MEDIUM_CONFIDENCE,
                needs_review=False,
                warning=None,
            )

    return CategorizationSuggestion(
        merchant_normalized=merchant_normalized,
        category_id=None,
        category_name=None,
        source=None,
        confidence=None,
        needs_review=False,
        warning=None,
    )
