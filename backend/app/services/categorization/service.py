from __future__ import annotations

import uuid
from decimal import Decimal

from sqlalchemy.orm import Session

from app.ingestion.banks.bnp_paribas.merchant import (
    looks_mixed_bnp_description,
    normalize_bnp_merchant,
)
from app.models.categorization_rule import CategorizationRule
from app.models.category import Category
from app.models.transaction import Transaction
from app.models.user import User
from app.repositories.categories import CategoryRepository
from app.repositories.categorization_rules import CategorizationRuleRepository
from app.repositories.transactions import TransactionRepository
from app.services.categorization.catalog import STARTER_CATEGORIES
from app.services.categorization.confidence import (
    MANUAL_CONFIDENCE,
    MERCHANT_MAX_LENGTH,
    PREFILL_MINIMUM,
)
from app.services.categorization.matcher import CategorizationSuggestion, suggest_category
from app.services.categorization.normalize import generic_merchant, merchant_is_safe


class CategorizationError(ValueError):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class CategorizationService:
    def __init__(self, session: Session) -> None:
        self._session = session
        self._categories = CategoryRepository(session)
        self._rules = CategorizationRuleRepository(session)
        self._transactions = TransactionRepository(session)

    def ensure_starter_categories(self, user_id: uuid.UUID) -> list[Category]:
        existing = {category.name: category for category in self._categories.list_for_user(user_id)}
        for name in STARTER_CATEGORIES:
            if name not in existing:
                existing[name] = self._categories.add(Category(user_id=user_id, name=name))
        return self._categories.list_for_user(user_id)

    def merchant_for(self, description: str, *, source_type: str) -> str | None:
        if source_type == "pdf":
            return normalize_bnp_merchant(description)
        return generic_merchant(description)

    def suggest(
        self,
        user_id: uuid.UUID,
        *,
        description_original: str,
        amount: Decimal | None,
        source_type: str,
        extraction_quality: str | None,
    ) -> CategorizationSuggestion:
        categories = self.ensure_starter_categories(user_id)
        merchant = self.merchant_for(description_original, source_type=source_type)
        unsafe_reason = self._unsafe_suggestion_reason(
            description_original, merchant, source_type=source_type
        )
        if unsafe_reason is not None:
            return CategorizationSuggestion(
                merchant_normalized=None,
                category_id=None,
                category_name=None,
                source=None,
                confidence=None,
                needs_review=True,
                warning=unsafe_reason,
            )
        return suggest_category(
            description_original=description_original,
            merchant_normalized=merchant,
            amount=amount,
            categories=categories,
            rules=self._rules.list_for_user(user_id),
            extraction_quality=extraction_quality,
        )

    def _unsafe_suggestion_reason(
        self, description_original: str, merchant: str | None, *, source_type: str
    ) -> str | None:
        if source_type == "pdf" and looks_mixed_bnp_description(description_original):
            return "Stored description looks mixed; category was not suggested"
        if merchant is not None and not merchant_is_safe(
            merchant, max_length=MERCHANT_MAX_LENGTH
        ):
            return "Normalized merchant is too long to store safely"
        return None

    def safe_merchant(self, merchant: str | None) -> str | None:
        if merchant_is_safe(merchant, max_length=MERCHANT_MAX_LENGTH):
            return merchant
        return None

    def apply_suggestion_fields(
        self, suggestion: CategorizationSuggestion
    ) -> tuple[uuid.UUID | None, str | None, Decimal | None, str | None]:
        merchant = self.safe_merchant(suggestion.merchant_normalized)
        if (
            suggestion.category_id is not None
            and suggestion.confidence is not None
            and suggestion.confidence >= PREFILL_MINIMUM
            and not suggestion.needs_review
        ):
            return (
                suggestion.category_id,  # type: ignore[return-value]
                suggestion.source,
                suggestion.confidence,
                merchant,
            )
        return None, None, None, merchant

    def save_rule(
        self,
        user: User,
        *,
        category_id: uuid.UUID,
        pattern: str,
        match_field: str = "merchant",
        match_type: str = "contains",
        priority: int = 100,
    ) -> CategorizationRule:
        category = self._categories.get_for_user(user.id, category_id)
        if category is None:
            raise CategorizationError("Category not found", status_code=404)
        cleaned = pattern.strip()
        if not cleaned:
            raise CategorizationError("Rule pattern is required")
        if match_field not in {"merchant", "description"}:
            raise CategorizationError("Unsupported match field")
        if match_type not in {"exact", "contains"}:
            raise CategorizationError("Unsupported match type")
        existing = [
            rule
            for rule in self._rules.list_for_user(user.id)
            if rule.match_field == match_field
            and rule.match_type == match_type
            and rule.pattern == cleaned
        ]
        if existing:
            rule = existing[0]
            rule.category_id = category.id
            rule.is_active = True
            rule.priority = priority
            return rule
        return self._rules.add(
            CategorizationRule(
                user_id=user.id,
                category_id=category.id,
                pattern=cleaned[:200],
                match_field=match_field,
                match_type=match_type,
                priority=priority,
                is_active=True,
            )
        )

    def list_rules(self, user_id: uuid.UUID) -> list[CategorizationRule]:
        return self._rules.list_for_user(user_id)

    def update_transaction_category(
        self,
        user: User,
        transaction_id: uuid.UUID,
        *,
        category_id: uuid.UUID | None,
        clear_category: bool,
        save_rule: bool,
    ) -> Transaction:
        transaction = self._transactions.get_for_user(user.id, transaction_id)
        if transaction is None:
            raise CategorizationError("Transaction not found", status_code=404)
        if clear_category or category_id is None:
            transaction.category_id = None
        else:
            category = self._categories.get_for_user(user.id, category_id)
            if category is None:
                raise CategorizationError("Category not found", status_code=404)
            transaction.category_id = category.id
        transaction.categorization_source = "manual"
        transaction.categorization_confidence = MANUAL_CONFIDENCE
        if transaction.merchant_normalized is None:
            source_type = (
                "pdf" if (transaction.source_reference or "").startswith("pdf:") else "csv"
            )
            transaction.merchant_normalized = self.safe_merchant(
                self.merchant_for(
                    transaction.description_original, source_type=source_type
                )
            )
        if save_rule and transaction.category_id is not None:
            pattern = transaction.merchant_normalized or transaction.description_original
            self.save_rule(
                user,
                category_id=transaction.category_id,
                pattern=pattern,
                match_field="merchant" if transaction.merchant_normalized else "description",
                match_type="contains",
            )
        self._session.commit()
        self._session.refresh(transaction)
        return transaction

    def recategorize_preview(self, user_id: uuid.UUID) -> dict[str, object]:
        return self._recategorize(user_id, apply=False)

    def recategorize_apply(self, user_id: uuid.UUID) -> dict[str, object]:
        result = self._recategorize(user_id, apply=True)
        self._session.commit()
        return result

    def _recategorize(self, user_id: uuid.UUID, *, apply: bool) -> dict[str, object]:
        self.ensure_starter_categories(user_id)
        rows = self._transactions.list_for_user(user_id, limit=500, offset=0)
        # Recategorize needs the full imported uncategorized set, not one page.
        rows = self._all_user_transactions(user_id)
        categorized = 0
        needs_review = 0
        remain_uncategorized = 0
        skipped_protected = 0
        candidates: list[dict[str, object]] = []
        for transaction in rows:
            if transaction.import_batch_id is None:
                skipped_protected += 1
                if transaction.category_id is None:
                    remain_uncategorized += 1
                continue
            if transaction.categorization_source in {"seed", "manual"}:
                skipped_protected += 1
                if transaction.category_id is None:
                    remain_uncategorized += 1
                continue
            if transaction.category_id is not None:
                continue
            source_type = (
                "pdf" if (transaction.source_reference or "").startswith("pdf:") else "csv"
            )
            suggestion = self.suggest(
                user_id,
                description_original=transaction.description_original,
                amount=transaction.amount,
                source_type=source_type,
                extraction_quality="high",
            )
            category_id, source, confidence, merchant = self.apply_suggestion_fields(suggestion)
            merchant = self.safe_merchant(merchant)
            item = {
                "transaction_id": str(transaction.id),
                "description_original": transaction.description_original,
                "merchant_normalized": merchant,
                "suggested_category_id": str(category_id) if category_id else None,
                "categorization_source": source,
                "needs_review": suggestion.needs_review,
                "warning": suggestion.warning,
            }
            candidates.append(item)
            if suggestion.needs_review:
                needs_review += 1
                remain_uncategorized += 1
                continue
            if category_id is None:
                remain_uncategorized += 1
                if apply and merchant:
                    transaction.merchant_normalized = merchant
                continue
            categorized += 1
            if apply:
                transaction.category_id = category_id  # type: ignore[assignment]
                transaction.merchant_normalized = merchant
                transaction.categorization_source = source
                transaction.categorization_confidence = confidence
        uncategorized_total = sum(1 for row in rows if row.category_id is None)
        if apply:
            uncategorized_total = sum(
                1 for row in self._all_user_transactions(user_id) if row.category_id is None
            )
        return {
            "candidate_count": len(candidates),
            "categorized_count": categorized,
            "needs_review_count": needs_review,
            "remain_uncategorized_count": (
                remain_uncategorized if not apply else uncategorized_total
            ),
            "skipped_protected_count": skipped_protected,
            "candidates": candidates,
        }

    def _all_user_transactions(self, user_id: uuid.UUID) -> list[Transaction]:
        collected: list[Transaction] = []
        offset = 0
        while True:
            page = self._transactions.list_for_user(user_id, limit=500, offset=offset)
            collected.extend(page)
            if len(page) < 500:
                break
            offset += 500
        return collected
