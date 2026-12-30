import { useEffect, useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  getAccounts,
  getAnalyticsAccounts,
  getAnalyticsCategories,
  getAnalyticsInsights,
  getAnalyticsMonthly,
  getAnalyticsOverview,
  type AccountResponse,
  type AccountsAnalyticsResponse,
  type CategoryBreakdownResponse,
  type InsightsResponse,
  type MonthlySeriesResponse,
  type OverviewResponse,
} from "../../lib/api";

type LoadState =
  | { kind: "loading" }
  | {
      kind: "ok";
      accounts: AccountResponse[];
      overview: OverviewResponse;
      monthly: MonthlySeriesResponse;
      categories: CategoryBreakdownResponse;
      accountAnalytics: AccountsAnalyticsResponse;
      insights: InsightsResponse;
    }
  | { kind: "error"; message: string };

function displayMoney(value: string | null, currency: string | null): string {
  if (value === null) {
    return "Unknown";
  }
  return currency ? `${value} ${currency}` : value;
}

function chartNumber(value: string | null): number | null {
  if (value === null) {
    return null;
  }
  return Number(value);
}

export default function OverviewScreen() {
  const [accountId, setAccountId] = useState("");
  const [dateFrom, setDateFrom] = useState("2026-12-01");
  const [dateTo, setDateTo] = useState("2026-12-31");
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setState({ kind: "loading" });
      const query = {
        dateFrom: dateFrom || undefined,
        dateTo: dateTo || undefined,
        accountId: accountId || undefined,
      };
      try {
        const [accounts, overview, monthly, categories, accountAnalytics, insights] =
          await Promise.all([
            getAccounts(),
            getAnalyticsOverview(query),
            getAnalyticsMonthly(query),
            getAnalyticsCategories(query),
            getAnalyticsAccounts(query),
            getAnalyticsInsights(query),
          ]);
        if (!cancelled) {
          setState({
            kind: "ok",
            accounts,
            overview,
            monthly,
            categories,
            accountAnalytics,
            insights,
          });
        }
      } catch (error) {
        if (!cancelled) {
          const message = error instanceof Error ? error.message : "Analytics request failed";
          setState({ kind: "error", message });
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [accountId, dateFrom, dateTo]);

  const currency = state.kind === "ok" ? state.overview.filters.currency : null;

  const monthlyChart = useMemo(() => {
    if (state.kind !== "ok") {
      return [];
    }
    return state.monthly.months.map((point) => ({
      month: point.month,
      incomeLabel: point.income,
      expensesLabel: point.expenses,
      netLabel: point.net,
      income: chartNumber(point.income),
      expenses: chartNumber(point.expenses),
      net: chartNumber(point.net),
    }));
  }, [state]);

  const categoryChart = useMemo(() => {
    if (state.kind !== "ok") {
      return [];
    }
    return state.categories.categories.map((row) => ({
      name: row.name,
      totalLabel: row.total,
      total: chartNumber(row.total),
    }));
  }, [state]);

  return (
    <section className="rounded-xl border border-stone-300 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-4">
        <div>
          <h2 className="text-lg font-medium">Overview</h2>
          <p className="mt-1 text-sm text-stone-600">
            Historical totals from imported or seeded ledger rows. This is not a live bank feed.
          </p>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <label className="text-sm text-stone-600">
            From
            <input
              type="date"
              className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2 text-stone-900"
              data-testid="overview-date-from"
              value={dateFrom}
              onChange={(event) => setDateFrom(event.target.value)}
            />
          </label>
          <label className="text-sm text-stone-600">
            To
            <input
              type="date"
              className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2 text-stone-900"
              data-testid="overview-date-to"
              value={dateTo}
              onChange={(event) => setDateTo(event.target.value)}
            />
          </label>
          <label className="text-sm text-stone-600">
            Account
            <select
              className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2 text-stone-900"
              data-testid="overview-account-filter"
              value={accountId}
              onChange={(event) => setAccountId(event.target.value)}
            >
              <option value="">All accounts</option>
              {state.kind === "ok" &&
                state.accounts.map((account) => (
                  <option key={account.id} value={account.id}>
                    {account.account_name}
                  </option>
                ))}
            </select>
          </label>
        </div>
      </div>

      {state.kind === "loading" && <p className="mt-4 text-stone-600">Loading overview…</p>}
      {state.kind === "error" && (
        <p className="mt-4 text-red-700" data-testid="overview-error">
          Could not load overview: {state.message}
        </p>
      )}
      {state.kind === "ok" && (
        <div className="mt-6 space-y-8">
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <article className="rounded-lg border border-stone-200 p-4">
              <p className="text-sm text-stone-500">Income</p>
              <p className="mt-2 font-mono text-xl" data-testid="overview-income">
                {displayMoney(state.overview.income, currency)}
              </p>
            </article>
            <article className="rounded-lg border border-stone-200 p-4">
              <p className="text-sm text-stone-500">Expenses</p>
              <p className="mt-2 font-mono text-xl" data-testid="overview-expenses">
                {displayMoney(state.overview.expenses, currency)}
              </p>
            </article>
            <article className="rounded-lg border border-stone-200 p-4">
              <p className="text-sm text-stone-500">Net cash flow</p>
              <p className="mt-2 font-mono text-xl" data-testid="overview-net">
                {displayMoney(state.overview.net_cash_flow, currency)}
              </p>
            </article>
            <article className="rounded-lg border border-stone-200 p-4">
              <p className="text-sm text-stone-500">Transactions</p>
              <p className="mt-2 font-mono text-xl" data-testid="overview-count">
                {state.overview.transaction_count}
              </p>
              <p className="mt-1 text-xs text-stone-500">
                Excluded transfers: {state.overview.excluded_transfer_count}
              </p>
            </article>
          </div>

          <div>
            <h3 className="text-base font-medium">Balances</h3>
            <p className="mt-1 text-sm text-stone-600">
              Consolidated recorded balance:{" "}
              <span data-testid="overview-consolidated-balance">
                {displayMoney(
                  state.overview.consolidated_balance.amount,
                  state.overview.consolidated_balance.currency,
                )}
              </span>{" "}
              ({state.overview.consolidated_balance.kind})
            </p>
            <p className="mt-1 text-xs text-stone-500">{state.overview.freshness.source_label}</p>
            {state.overview.freshness.last_committed_import_at && (
              <p className="text-xs text-stone-500">
                Last committed import: {state.overview.freshness.last_committed_import_at}
              </p>
            )}
          </div>

          {state.overview.warnings.length > 0 && (
            <ul className="space-y-1 text-sm text-amber-800" data-testid="overview-warnings">
              {state.overview.warnings.map((warning) => (
                <li key={warning.code}>{warning.message}</li>
              ))}
            </ul>
          )}

          {monthlyChart.length === 0 ? (
            <p className="text-sm text-stone-600" data-testid="overview-monthly-empty">
              No monthly series for this range.
            </p>
          ) : (
            <div className="grid gap-6 lg:grid-cols-2">
              <div>
                <h3 className="mb-3 text-base font-medium">Monthly income vs expenses</h3>
                <div className="h-64" data-testid="overview-monthly-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monthlyChart}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="month" />
                      <YAxis />
                      <Tooltip
                        formatter={(_value, name, item) => {
                          const payload = item.payload as {
                            incomeLabel: string | null;
                            expensesLabel: string | null;
                          };
                          if (name === "income") {
                            return payload.incomeLabel ?? "Unknown";
                          }
                          return payload.expensesLabel ?? "Unknown";
                        }}
                      />
                      <Legend />
                      <Bar dataKey="income" fill="#44403c" isAnimationActive={false} />
                      <Bar dataKey="expenses" fill="#a8a29e" isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>
              <div>
                <h3 className="mb-3 text-base font-medium">Net cash flow trend</h3>
                <div className="h-64" data-testid="overview-net-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={monthlyChart}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="month" />
                      <YAxis />
                      <Tooltip
                        formatter={(_value, _name, item) => {
                          const payload = item.payload as { netLabel: string | null };
                          return payload.netLabel ?? "Unknown";
                        }}
                      />
                      <Line
                        type="monotone"
                        dataKey="net"
                        stroke="#1c1917"
                        strokeWidth={2}
                        isAnimationActive={false}
                      />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          )}

          <div>
            <h3 className="mb-3 text-base font-medium">Spending by category</h3>
            {state.categories.categories.length === 0 ? (
              <p className="text-sm text-stone-600" data-testid="overview-categories-empty">
                No expenses in this range.
              </p>
            ) : (
              <div className="grid gap-6 lg:grid-cols-2">
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={categoryChart} layout="vertical">
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis type="number" />
                      <YAxis type="category" dataKey="name" width={100} />
                      <Tooltip
                        formatter={(_value, _name, item) => {
                          const payload = item.payload as { totalLabel: string };
                          return payload.totalLabel;
                        }}
                      />
                      <Bar dataKey="total" fill="#44403c" isAnimationActive={false} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <div className="overflow-x-auto">
                  <table className="min-w-full text-left text-sm" data-testid="overview-categories">
                    <thead className="border-b border-stone-200 text-stone-500">
                      <tr>
                        <th className="py-2 pr-4 font-medium">Category</th>
                        <th className="py-2 pr-4 font-medium">Total</th>
                        <th className="py-2 pr-4 font-medium">Percent</th>
                        <th className="py-2 font-medium">Count</th>
                      </tr>
                    </thead>
                    <tbody>
                      {state.categories.categories.map((row) => (
                        <tr key={row.name} className="border-b border-stone-100">
                          <td className="py-2 pr-4">{row.name}</td>
                          <td className="py-2 pr-4 font-mono">{row.total}</td>
                          <td className="py-2 pr-4 font-mono">
                            {row.percent_of_expenses ?? "—"}
                          </td>
                          <td className="py-2">{row.transaction_count}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>

          <div>
            <h3 className="mb-3 text-base font-medium">Account summaries</h3>
            <div className="overflow-x-auto">
              <table className="min-w-full text-left text-sm" data-testid="overview-accounts">
                <thead className="border-b border-stone-200 text-stone-500">
                  <tr>
                    <th className="py-2 pr-4 font-medium">Account</th>
                    <th className="py-2 pr-4 font-medium">Income</th>
                    <th className="py-2 pr-4 font-medium">Expenses</th>
                    <th className="py-2 pr-4 font-medium">Net</th>
                    <th className="py-2 pr-4 font-medium">Recorded</th>
                    <th className="py-2 font-medium">Calculated</th>
                  </tr>
                </thead>
                <tbody>
                  {state.accountAnalytics.accounts.map((row) => (
                    <tr key={row.account_id} className="border-b border-stone-100">
                      <td className="py-2 pr-4">{row.account_name}</td>
                      <td className="py-2 pr-4 font-mono">{row.income ?? "Unknown"}</td>
                      <td className="py-2 pr-4 font-mono">{row.expenses ?? "Unknown"}</td>
                      <td className="py-2 pr-4 font-mono">{row.net ?? "Unknown"}</td>
                      <td className="py-2 pr-4 font-mono">
                        {row.recorded_balance.amount ?? "Unknown"}
                      </td>
                      <td className="py-2 font-mono">
                        {row.calculated_balance.amount ?? "Unknown"}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div>
            <h3 className="mb-3 text-base font-medium">Period comparison</h3>
            {state.insights.previous_period ? (
              <dl className="grid gap-2 text-sm sm:grid-cols-3">
                <div>
                  <dt className="text-stone-500">Previous income</dt>
                  <dd className="font-mono">
                    {state.insights.previous_period.income ?? "Unknown"}
                  </dd>
                </div>
                <div>
                  <dt className="text-stone-500">Previous expenses</dt>
                  <dd className="font-mono">
                    {state.insights.previous_period.expenses ?? "Unknown"}
                  </dd>
                </div>
                <div>
                  <dt className="text-stone-500">Previous net</dt>
                  <dd className="font-mono">{state.insights.previous_period.net ?? "Unknown"}</dd>
                </div>
              </dl>
            ) : (
              <p className="text-sm text-stone-600">No previous period is available.</p>
            )}
            <p className="mt-3 text-sm text-stone-600">
              Average monthly income {state.insights.average_monthly_income ?? "Unknown"} · Average
              monthly expenses {state.insights.average_monthly_expenses ?? "Unknown"}
            </p>
          </div>
        </div>
      )}
    </section>
  );
}
