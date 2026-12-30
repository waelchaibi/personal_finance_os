"""Deterministic analytics. All money math uses Decimal. Never float."""

from __future__ import annotations

import uuid
from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.core.money import as_money
from app.models.account import Account
from app.models.document import Document
from app.models.transaction import Transaction
from app.repositories.analytics import AnalyticsRepository
from app.schemas.analytics import (
    AccountAnalyticsRead,
    AccountBalanceRead,
    AccountsAnalyticsRead,
    AnalyticsFilters,
    AnalyticsWarning,
    BalanceRead,
    CategoryBreakdownRead,
    CategorySpendRead,
    FreshnessRead,
    InsightsRead,
    LargestTransactionRead,
    MonthlyPoint,
    MonthlySeriesRead,
    MonthlySpendPoint,
    OverviewRead,
    PeriodComparisonRead,
)

POSTED = "posted"
PENDING = "pending"
UNCATEGORIZED = "Uncategorized"
ZERO = Decimal("0.00")
SOURCE_LABEL = "Imported or seeded ledger rows. This is not a live bank feed."


class AnalyticsError(ValueError):
    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def _warn(code: str, message: str) -> AnalyticsWarning:
    return AnalyticsWarning(code=code, message=message)


def _unknown_balance(currency: str | None, source: str | None = None) -> BalanceRead:
    return BalanceRead(
        kind="unknown",
        amount=None,
        currency=currency,
        as_of=None,
        source=source,
        reliability="unknown",
    )


def _month_key(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def _iter_months(date_from: date, date_to: date) -> list[str]:
    months: list[str] = []
    year, month = date_from.year, date_from.month
    while (year, month) <= (date_to.year, date_to.month):
        months.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            month = 1
            year += 1
    return months


def _percent(part: Decimal, whole: Decimal) -> Decimal | None:
    if whole == ZERO:
        return None
    return (part / whole * Decimal("100")).quantize(Decimal("0.01"))


def _average(total: Decimal, month_count: int) -> Decimal | None:
    if month_count <= 0:
        return None
    return as_money(total / Decimal(month_count))


def _previous_equivalent_range(date_from: date, date_to: date) -> tuple[date, date]:
    last_day = monthrange(date_to.year, date_to.month)[1]
    if date_from.day == 1 and date_to.day == last_day:
        month_span = (date_to.year - date_from.year) * 12 + (date_to.month - date_from.month) + 1
        previous_to = date_from - timedelta(days=1)
        start_month = previous_to.month - month_span + 1
        start_year = previous_to.year
        while start_month <= 0:
            start_month += 12
            start_year -= 1
        return date(start_year, start_month, 1), previous_to
    duration = (date_to - date_from).days + 1
    previous_to = date_from - timedelta(days=1)
    previous_from = previous_to - timedelta(days=duration - 1)
    return previous_from, previous_to


class _Scope:
    def __init__(
        self,
        *,
        accounts: list[Account],
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
        mixed_currency: bool,
        currency: str | None,
        transactions: list[Transaction],
        cash_flow: list[Transaction],
        transfers: list[Transaction],
        warnings: list[AnalyticsWarning],
    ) -> None:
        self.accounts = accounts
        self.date_from = date_from
        self.date_to = date_to
        self.account_id = account_id
        self.include_pending = include_pending
        self.mixed_currency = mixed_currency
        self.currency = currency
        self.transactions = transactions
        self.cash_flow = cash_flow
        self.transfers = transfers
        self.warnings = warnings

    def filters(self) -> AnalyticsFilters:
        return AnalyticsFilters(
            date_from=self.date_from,
            date_to=self.date_to,
            account_id=self.account_id,
            include_pending=self.include_pending,
            currency=self.currency,
        )


class AnalyticsService:
    def __init__(self, session: Session) -> None:
        self._repo = AnalyticsRepository(session)

    def overview(
        self,
        user_id: uuid.UUID,
        *,
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
    ) -> OverviewRead:
        scope = self._scope(user_id, date_from, date_to, account_id, include_pending)
        income, expenses, net = self._cash_flow_totals(scope)
        account_balances = [self._account_balances(user_id, account) for account in scope.accounts]
        consolidated = self._consolidated_balance(account_balances, scope)
        return OverviewRead(
            filters=scope.filters(),
            income=income,
            expenses=expenses,
            net_cash_flow=net,
            transaction_count=len(scope.cash_flow),
            excluded_transfer_count=len(scope.transfers),
            accounts=account_balances,
            consolidated_balance=consolidated,
            freshness=self._freshness(user_id, scope),
            warnings=scope.warnings,
        )

    def monthly(
        self,
        user_id: uuid.UUID,
        *,
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
    ) -> MonthlySeriesRead:
        scope = self._scope(user_id, date_from, date_to, account_id, include_pending)
        return MonthlySeriesRead(
            filters=scope.filters(),
            months=self._monthly_points(scope),
            warnings=scope.warnings,
        )

    def categories(
        self,
        user_id: uuid.UUID,
        *,
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
    ) -> CategoryBreakdownRead:
        scope = self._scope(user_id, date_from, date_to, account_id, include_pending)
        rows, expense_total, extra = self._category_rows(user_id, scope)
        warnings = list(scope.warnings) + extra
        return CategoryBreakdownRead(
            filters=scope.filters(),
            categories=rows,
            expense_total=expense_total,
            warnings=warnings,
        )

    def accounts(
        self,
        user_id: uuid.UUID,
        *,
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
    ) -> AccountsAnalyticsRead:
        scope = self._scope(user_id, date_from, date_to, account_id, include_pending)
        rows: list[AccountAnalyticsRead] = []
        for account in scope.accounts:
            cash = [row for row in scope.cash_flow if row.account_id == account.id]
            transfers = [row for row in scope.transfers if row.account_id == account.id]
            income, expenses, net = self._totals_for(cash, mixed=False)
            transfer_in = sum((row.amount for row in transfers if row.amount > ZERO), ZERO)
            transfer_out = sum((-row.amount for row in transfers if row.amount < ZERO), ZERO)
            balances = self._account_balances(user_id, account)
            rows.append(
                AccountAnalyticsRead(
                    account_id=account.id,
                    account_name=account.account_name,
                    currency=account.currency,
                    income=income,
                    expenses=expenses,
                    net=net,
                    transaction_count=len(cash),
                    excluded_transfer_count=len(transfers),
                    transfer_in=as_money(transfer_in),
                    transfer_out=as_money(transfer_out),
                    recorded_balance=balances.recorded_balance,
                    calculated_balance=balances.calculated_balance,
                    displayed_balance=balances.displayed_balance,
                )
            )
        income, expenses, net = self._cash_flow_totals(scope)
        return AccountsAnalyticsRead(
            filters=scope.filters(),
            accounts=rows,
            consolidated_income=income,
            consolidated_expenses=expenses,
            consolidated_net=net,
            consolidated_transaction_count=len(scope.cash_flow),
            consolidated_excluded_transfer_count=len(scope.transfers),
            warnings=scope.warnings,
        )

    def insights(
        self,
        user_id: uuid.UUID,
        *,
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
    ) -> InsightsRead:
        scope = self._scope(user_id, date_from, date_to, account_id, include_pending)
        months = self._monthly_points(scope)
        month_count = len(months)
        income, expenses, net = self._cash_flow_totals(scope)
        avg_income = None if income is None else _average(income, month_count)
        avg_expenses = None if expenses is None else _average(expenses, month_count)
        categories, _, extra = self._category_rows(user_id, scope)
        highest = categories[:5]
        largest = self._largest_expenses(scope)
        previous = self._previous_period(
            user_id, scope, income, expenses, net
        )
        trend = [
            MonthlySpendPoint(month=point.month, expenses=point.expenses) for point in months
        ]
        warnings = list(scope.warnings) + extra
        if month_count == 0:
            warnings.append(
                _warn("no_months", "No month range is available for monthly averages.")
            )
        return InsightsRead(
            filters=scope.filters(),
            average_monthly_income=avg_income,
            average_monthly_expenses=avg_expenses,
            highest_spending_categories=highest,
            largest_transactions=largest,
            previous_period=previous,
            monthly_spending_trend=trend,
            warnings=warnings,
        )

    def _scope(
        self,
        user_id: uuid.UUID,
        date_from: date | None,
        date_to: date | None,
        account_id: uuid.UUID | None,
        include_pending: bool,
    ) -> _Scope:
        if (date_from is None) != (date_to is None):
            raise AnalyticsError("date_from and date_to must both be provided or both omitted")
        if date_from is not None and date_to is not None and date_from > date_to:
            raise AnalyticsError("date_from must be on or before date_to")

        accounts = self._selected_accounts(user_id, account_id)
        currencies = {account.currency for account in accounts}
        mixed = len(currencies) > 1
        currency = None if mixed or not currencies else next(iter(currencies))
        warnings: list[AnalyticsWarning] = []
        if mixed:
            warnings.append(
                _warn(
                    "mixed_currency",
                    "Accounts use more than one currency. "
                    "Totals are not mixed without an exchange-rate source.",
                )
            )

        account_ids = [account.id for account in accounts]
        unbounded = self._repo.list_transactions(user_id, account_ids=account_ids)
        allowed_statuses = {POSTED, PENDING} if include_pending else {POSTED}
        unknown_status = [
            row for row in unbounded if row.status not in {POSTED, PENDING}
        ]
        if unknown_status:
            warnings.append(
                _warn(
                    "unknown_status",
                    "Transactions with an unrecognized status are excluded from totals.",
                )
            )
        status_rows = [row for row in unbounded if row.status in allowed_statuses]
        pending_excluded = (
            0
            if include_pending
            else sum(1 for row in unbounded if row.status == PENDING)
        )
        if pending_excluded:
            warnings.append(
                _warn(
                    "pending_excluded",
                    "Pending transactions are excluded from posted totals.",
                )
            )

        resolved_from = date_from
        resolved_to = date_to
        if resolved_from is None or resolved_to is None:
            posted_dates = [row.transaction_date for row in status_rows]
            if posted_dates:
                resolved_from = min(posted_dates)
                resolved_to = max(posted_dates)
            else:
                resolved_from = None
                resolved_to = None
                warnings.append(
                    _warn(
                        "empty_ledger",
                        "No posted transactions are available to determine a date range.",
                    )
                )

        if resolved_from is not None and resolved_to is not None:
            ranged = [
                row
                for row in status_rows
                if resolved_from <= row.transaction_date <= resolved_to
            ]
        else:
            ranged = []

        if not ranged and resolved_from is not None:
            warnings.append(
                _warn("empty_range", "No in-scope transactions fall in the selected date range.")
            )

        cash_flow = [row for row in ranged if not row.is_internal_transfer]
        transfers = [row for row in ranged if row.is_internal_transfer]
        pair_count = self._likely_unflagged_pairs(ranged)
        if pair_count:
            warnings.append(
                _warn(
                    "likely_unflagged_transfers",
                    f"{pair_count} opposite-signed same-amount pair(s) across accounts "
                    "are not flagged as internal transfers.",
                )
            )
        warnings.append(
            _warn(
                "refund_treatment",
                "Unlinked inflows count as income. Refunds are not subtracted from "
                "expenses until they can be linked to original spending.",
            )
        )

        return _Scope(
            accounts=accounts,
            date_from=resolved_from,
            date_to=resolved_to,
            account_id=account_id,
            include_pending=include_pending,
            mixed_currency=mixed,
            currency=currency,
            transactions=ranged,
            cash_flow=cash_flow,
            transfers=transfers,
            warnings=warnings,
        )

    def _selected_accounts(
        self, user_id: uuid.UUID, account_id: uuid.UUID | None
    ) -> list[Account]:
        if account_id is not None:
            account = self._repo.get_account(user_id, account_id)
            if account is None:
                raise AnalyticsError("Account not found", status_code=404)
            return [account]
        return [account for account in self._repo.list_accounts(user_id) if account.is_active]

    def _cash_flow_totals(
        self, scope: _Scope
    ) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
        return self._totals_for(scope.cash_flow, mixed=scope.mixed_currency)

    def _totals_for(
        self, rows: list[Transaction], *, mixed: bool
    ) -> tuple[Decimal | None, Decimal | None, Decimal | None]:
        if mixed:
            return None, None, None
        income = sum((row.amount for row in rows if row.amount > ZERO), ZERO)
        expenses = sum((-row.amount for row in rows if row.amount < ZERO), ZERO)
        income_m = as_money(income)
        expenses_m = as_money(expenses)
        return income_m, expenses_m, as_money(income_m - expenses_m)

    def _monthly_points(self, scope: _Scope) -> list[MonthlyPoint]:
        if scope.date_from is None or scope.date_to is None:
            return []
        grouped: dict[str, list[Transaction]] = defaultdict(list)
        for row in scope.cash_flow:
            grouped[_month_key(row.transaction_date)].append(row)
        points: list[MonthlyPoint] = []
        for month in _iter_months(scope.date_from, scope.date_to):
            income, expenses, net = self._totals_for(
                grouped.get(month, []), mixed=scope.mixed_currency
            )
            points.append(
                MonthlyPoint(
                    month=month,
                    income=income,
                    expenses=expenses,
                    net=net,
                    transaction_count=0 if scope.mixed_currency else len(grouped.get(month, [])),
                )
            )
        return points

    def _category_rows(
        self, user_id: uuid.UUID, scope: _Scope
    ) -> tuple[list[CategorySpendRead], Decimal | None, list[AnalyticsWarning]]:
        extra: list[AnalyticsWarning] = []
        if scope.mixed_currency:
            return [], None, extra
        names = {category.id: category.name for category in self._repo.list_categories(user_id)}
        totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
        counts: dict[str, int] = defaultdict(int)
        expense_total = ZERO
        for row in scope.cash_flow:
            if row.amount >= ZERO:
                continue
            name = names.get(row.category_id, UNCATEGORIZED) if row.category_id else UNCATEGORIZED
            amount = as_money(-row.amount)
            totals[name] += amount
            counts[name] += 1
            expense_total += amount
        expense_total = as_money(expense_total)
        if expense_total == ZERO:
            extra.append(
                _warn(
                    "zero_expenses",
                    "Expense total is zero, so category percentages are omitted.",
                )
            )
        rows = [
            CategorySpendRead(
                name=name,
                total=as_money(total),
                percent_of_expenses=_percent(total, expense_total),
                transaction_count=counts[name],
            )
            for name, total in totals.items()
        ]
        rows.sort(key=lambda item: (-item.total, item.name))
        return rows, expense_total, extra

    def _account_balances(self, user_id: uuid.UUID, account: Account) -> AccountBalanceRead:
        recorded = self._recorded_balance(user_id, account)
        calculated = self._calculated_balance(user_id, account)
        if recorded.kind == "recorded" and recorded.reliability == "reliable":
            displayed = recorded
        elif calculated.kind == "calculated" and calculated.reliability == "reliable":
            displayed = calculated
        else:
            displayed = _unknown_balance(
                account.currency,
                "No reliable recorded or calculated balance is available.",
            )
        return AccountBalanceRead(
            account_id=account.id,
            account_name=account.account_name,
            currency=account.currency,
            recorded_balance=recorded,
            calculated_balance=calculated,
            displayed_balance=displayed,
        )

    def _recorded_balance(self, user_id: uuid.UUID, account: Account) -> BalanceRead:
        documents = self._repo.list_committed_documents(user_id, [account.id])
        latest = self._latest_recorded_document(documents)
        if latest is None or latest.recorded_closing_balance is None:
            return _unknown_balance(
                account.currency,
                "No committed statement closing balance is recorded for this account.",
            )
        if latest.recorded_closing_as_of is None:
            return BalanceRead(
                kind="unknown",
                amount=None,
                currency=account.currency,
                as_of=None,
                source="Committed statement closing balance without an as-of date.",
                reliability="incomplete",
            )
        return BalanceRead(
            kind="recorded",
            amount=as_money(latest.recorded_closing_balance),
            currency=account.currency,
            as_of=latest.recorded_closing_as_of,
            source="Committed statement closing balance",
            reliability="reliable",
        )

    def _latest_recorded_document(self, documents: list[Document]) -> Document | None:
        dated = [
            document
            for document in documents
            if document.recorded_closing_balance is not None
        ]
        if not dated:
            return None
        dated.sort(
            key=lambda document: (
                document.recorded_closing_as_of or date.min,
                document.created_at,
                str(document.id),
            ),
            reverse=True,
        )
        return dated[0]

    def _calculated_balance(self, user_id: uuid.UUID, account: Account) -> BalanceRead:
        if account.opening_balance is None or account.opening_balance_as_of is None:
            return _unknown_balance(
                account.currency,
                "Calculated balance needs an opening balance and an opening as-of date.",
            )
        documents = self._repo.list_committed_documents(user_id, [account.id])
        coverage = [
            document
            for document in documents
            if document.statement_period_start is not None
            and document.statement_period_end is not None
        ]
        if not coverage:
            return _unknown_balance(
                account.currency,
                "Calculated balance needs known statement coverage.",
            )
        coverage.sort(key=lambda document: document.statement_period_start or date.min)
        start = coverage[0].statement_period_start
        end = coverage[0].statement_period_end
        assert start is not None and end is not None
        for document in coverage[1:]:
            period_start = document.statement_period_start
            period_end = document.statement_period_end
            if period_start is None or period_end is None:
                continue
            if period_start > end + timedelta(days=1):
                return _unknown_balance(
                    account.currency,
                    "Statement coverage has a gap, so a calculated balance is not reported.",
                )
            if period_end > end:
                end = period_end
        as_of = account.opening_balance_as_of
        if start > as_of + timedelta(days=1) or end < as_of:
            return _unknown_balance(
                account.currency,
                "Statement coverage does not include the opening as-of date.",
            )
        movements = self._repo.list_transactions(
            user_id,
            account_ids=[account.id],
            date_from=as_of + timedelta(days=1),
            date_to=end,
        )
        posted = [row for row in movements if row.status == POSTED]
        total = as_money(account.opening_balance) + sum((row.amount for row in posted), ZERO)
        return BalanceRead(
            kind="calculated",
            amount=as_money(total),
            currency=account.currency,
            as_of=end,
            source="Opening balance plus posted movements over known statement coverage",
            reliability="reliable",
        )

    def _consolidated_balance(
        self, account_balances: list[AccountBalanceRead], scope: _Scope
    ) -> BalanceRead:
        if scope.mixed_currency:
            return _unknown_balance(
                None,
                "Consolidated balance is omitted because currencies differ.",
            )
        if not account_balances:
            return _unknown_balance(scope.currency, "No accounts are in scope.")
        displayed = [item.displayed_balance for item in account_balances]
        if any(item.amount is None or item.reliability != "reliable" for item in displayed):
            names = [
                item.account_name
                for item in account_balances
                if item.displayed_balance.amount is None
                or item.displayed_balance.reliability != "reliable"
            ]
            return BalanceRead(
                kind="unknown",
                amount=None,
                currency=scope.currency,
                as_of=None,
                source="Incomplete account balances: " + ", ".join(names),
                reliability="incomplete",
            )
        kinds = {item.kind for item in displayed}
        total = sum((item.amount or ZERO for item in displayed), ZERO)
        as_of_dates = [item.as_of for item in displayed if item.as_of is not None]
        return BalanceRead(
            kind=next(iter(kinds)) if len(kinds) == 1 else "recorded",
            amount=as_money(total),
            currency=scope.currency,
            as_of=min(as_of_dates) if as_of_dates else None,
            source="Sum of reliable account balances",
            reliability="reliable",
        )

    def _freshness(self, user_id: uuid.UUID, scope: _Scope) -> FreshnessRead:
        account_ids = [account.id for account in scope.accounts]
        latest = self._repo.latest_committed_import(user_id, account_ids)
        documents = self._repo.list_committed_documents(user_id, account_ids)
        statement_dates = [
            document.statement_period_end or document.recorded_closing_as_of
            for document in documents
            if document.statement_period_end is not None
            or document.recorded_closing_as_of is not None
        ]
        return FreshnessRead(
            last_committed_import_at=latest.updated_at if latest is not None else None,
            last_statement_date=max(statement_dates) if statement_dates else None,
            source_label=SOURCE_LABEL,
        )

    def _likely_unflagged_pairs(self, rows: list[Transaction]) -> int:
        candidates = [row for row in rows if not row.is_internal_transfer]
        used: set[uuid.UUID] = set()
        pairs = 0
        for index, left in enumerate(candidates):
            if left.id in used:
                continue
            for right in candidates[index + 1 :]:
                if right.id in used:
                    continue
                if left.account_id == right.account_id:
                    continue
                if left.amount == ZERO or right.amount == ZERO:
                    continue
                if left.amount + right.amount != ZERO:
                    continue
                used.add(left.id)
                used.add(right.id)
                pairs += 1
                break
        return pairs

    def _largest_expenses(self, scope: _Scope) -> list[LargestTransactionRead]:
        expenses = [row for row in scope.cash_flow if row.amount < ZERO]
        expenses.sort(key=lambda row: (row.amount, row.transaction_date, str(row.id)))
        return [
            LargestTransactionRead(
                id=row.id,
                account_id=row.account_id,
                transaction_date=row.transaction_date,
                description_original=row.description_original,
                amount=as_money(row.amount),
                currency=row.currency,
            )
            for row in expenses[:5]
        ]

    def _previous_period(
        self,
        user_id: uuid.UUID,
        scope: _Scope,
        income: Decimal | None,
        expenses: Decimal | None,
        net: Decimal | None,
    ) -> PeriodComparisonRead | None:
        if scope.date_from is None or scope.date_to is None:
            return None
        previous_from, previous_to = _previous_equivalent_range(scope.date_from, scope.date_to)
        previous_scope = self._scope(
            user_id,
            previous_from,
            previous_to,
            scope.account_id,
            scope.include_pending,
        )
        prev_income, prev_expenses, prev_net = self._cash_flow_totals(previous_scope)
        return PeriodComparisonRead(
            date_from=previous_from,
            date_to=previous_to,
            income=prev_income,
            expenses=prev_expenses,
            net=prev_net,
            income_delta=(
                None if income is None or prev_income is None else as_money(income - prev_income)
            ),
            expenses_delta=(
                None
                if expenses is None or prev_expenses is None
                else as_money(expenses - prev_expenses)
            ),
            net_delta=None if net is None or prev_net is None else as_money(net - prev_net),
        )
