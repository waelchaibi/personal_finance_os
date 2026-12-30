import { useEffect, useMemo, useState } from "react";

import {
  getAccounts,
  getTransactions,
  type AccountResponse,
  type TransactionResponse,
} from "../../lib/api";

type LoadState =
  | { kind: "loading" }
  | { kind: "ok"; accounts: AccountResponse[]; transactions: TransactionResponse[] }
  | { kind: "error"; message: string };

export default function TransactionsScreen() {
  const [accountId, setAccountId] = useState<string>("");
  const [state, setState] = useState<LoadState>({ kind: "loading" });

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setState({ kind: "loading" });
      try {
        const [accounts, transactions] = await Promise.all([
          getAccounts(),
          getTransactions(accountId || undefined),
        ]);
        if (!cancelled) {
          setState({ kind: "ok", accounts, transactions });
        }
      } catch (error) {
        if (!cancelled) {
          const message = error instanceof Error ? error.message : "Ledger request failed";
          setState({ kind: "error", message });
        }
      }
    }

    void load();
    return () => {
      cancelled = true;
    };
  }, [accountId]);

  const accountNames = useMemo(() => {
    if (state.kind !== "ok") {
      return new Map<string, string>();
    }
    return new Map(state.accounts.map((account) => [account.id, account.account_name]));
  }, [state]);

  return (
    <section className="rounded-xl border border-stone-300 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-lg font-medium">Transactions</h2>
          <p className="mt-1 text-sm text-stone-600">
            Synthetic local rows. This is not a live bank feed.
          </p>
        </div>
        <label className="text-sm text-stone-600">
          Account
          <select
            className="mt-1 block rounded-md border border-stone-300 bg-white px-3 py-2 text-stone-900"
            data-testid="account-filter"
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

      {state.kind === "loading" && <p className="mt-4 text-stone-600">Loading transactions…</p>}
      {state.kind === "error" && (
        <p className="mt-4 text-red-700" data-testid="transactions-error">
          Could not load transactions: {state.message}
        </p>
      )}
      {state.kind === "ok" && state.transactions.length === 0 && (
        <p className="mt-4 text-stone-600" data-testid="transactions-empty">
          No transactions for this account view.
        </p>
      )}
      {state.kind === "ok" && state.transactions.length > 0 && (
        <div className="mt-4 overflow-x-auto">
          <table className="min-w-full text-left text-sm" data-testid="transactions-table">
            <thead className="border-b border-stone-200 text-stone-500">
              <tr>
                <th className="py-2 pr-4 font-medium">Date</th>
                <th className="py-2 pr-4 font-medium">Description</th>
                <th className="py-2 pr-4 font-medium">Account</th>
                <th className="py-2 pr-4 font-medium">Amount</th>
                <th className="py-2 font-medium">Currency</th>
              </tr>
            </thead>
            <tbody>
              {state.transactions.map((row) => (
                <tr key={row.id} className="border-b border-stone-100">
                  <td className="py-2 pr-4 whitespace-nowrap">{row.transaction_date}</td>
                  <td className="py-2 pr-4">{row.description_original}</td>
                  <td className="py-2 pr-4">{accountNames.get(row.account_id) ?? row.account_id}</td>
                  <td
                    className="py-2 pr-4 font-mono"
                    data-testid="transaction-amount"
                  >
                    {row.amount}
                  </td>
                  <td className="py-2">{row.currency}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
