import uuid
from datetime import date, datetime

from pydantic import BaseModel, Field

from app.schemas.money import MoneyStr


class AnalyticsWarning(BaseModel):
    code: str
    message: str


class AnalyticsFilters(BaseModel):
    date_from: date | None
    date_to: date | None
    account_id: uuid.UUID | None
    include_pending: bool
    date_field: str = "transaction_date"
    currency: str | None = None


class BalanceRead(BaseModel):
    kind: str
    amount: MoneyStr | None
    currency: str | None
    as_of: date | None
    source: str | None
    reliability: str


class AccountBalanceRead(BaseModel):
    account_id: uuid.UUID
    account_name: str
    currency: str
    recorded_balance: BalanceRead
    calculated_balance: BalanceRead
    displayed_balance: BalanceRead


class FreshnessRead(BaseModel):
    last_committed_import_at: datetime | None
    last_statement_date: date | None
    source_label: str


class OverviewRead(BaseModel):
    filters: AnalyticsFilters
    income: MoneyStr | None
    expenses: MoneyStr | None
    net_cash_flow: MoneyStr | None
    transaction_count: int
    excluded_transfer_count: int
    accounts: list[AccountBalanceRead]
    consolidated_balance: BalanceRead
    freshness: FreshnessRead
    warnings: list[AnalyticsWarning] = Field(default_factory=list)


class MonthlyPoint(BaseModel):
    month: str
    income: MoneyStr | None
    expenses: MoneyStr | None
    net: MoneyStr | None
    transaction_count: int


class MonthlySeriesRead(BaseModel):
    filters: AnalyticsFilters
    months: list[MonthlyPoint]
    warnings: list[AnalyticsWarning] = Field(default_factory=list)


class CategorySpendRead(BaseModel):
    name: str
    total: MoneyStr
    percent_of_expenses: MoneyStr | None
    transaction_count: int


class CategoryBreakdownRead(BaseModel):
    filters: AnalyticsFilters
    categories: list[CategorySpendRead]
    expense_total: MoneyStr | None
    warnings: list[AnalyticsWarning] = Field(default_factory=list)


class AccountAnalyticsRead(BaseModel):
    account_id: uuid.UUID
    account_name: str
    currency: str
    income: MoneyStr | None
    expenses: MoneyStr | None
    net: MoneyStr | None
    transaction_count: int
    excluded_transfer_count: int
    transfer_in: MoneyStr
    transfer_out: MoneyStr
    recorded_balance: BalanceRead
    calculated_balance: BalanceRead
    displayed_balance: BalanceRead


class AccountsAnalyticsRead(BaseModel):
    filters: AnalyticsFilters
    accounts: list[AccountAnalyticsRead]
    consolidated_income: MoneyStr | None
    consolidated_expenses: MoneyStr | None
    consolidated_net: MoneyStr | None
    consolidated_transaction_count: int
    consolidated_excluded_transfer_count: int
    warnings: list[AnalyticsWarning] = Field(default_factory=list)


class LargestTransactionRead(BaseModel):
    id: uuid.UUID
    account_id: uuid.UUID
    transaction_date: date
    description_original: str
    amount: MoneyStr
    currency: str


class PeriodComparisonRead(BaseModel):
    date_from: date
    date_to: date
    income: MoneyStr | None
    expenses: MoneyStr | None
    net: MoneyStr | None
    income_delta: MoneyStr | None
    expenses_delta: MoneyStr | None
    net_delta: MoneyStr | None


class MonthlySpendPoint(BaseModel):
    month: str
    expenses: MoneyStr | None


class InsightsRead(BaseModel):
    filters: AnalyticsFilters
    average_monthly_income: MoneyStr | None
    average_monthly_expenses: MoneyStr | None
    highest_spending_categories: list[CategorySpendRead]
    largest_transactions: list[LargestTransactionRead]
    previous_period: PeriodComparisonRead | None
    monthly_spending_trend: list[MonthlySpendPoint]
    warnings: list[AnalyticsWarning] = Field(default_factory=list)
