import { useEffect, useMemo, useState } from "react";

import {
  applyDescriptionRepair,
  applyRecategorize,
  getAccounts,
  getCategories,
  getTransactions,
  previewDescriptionRepair,
  previewRecategorize,
  updateTransactionCategory,
  type AccountResponse,
  type CategoryResponse,
  type DescriptionRepairResponse,
  type RecategorizeResponse,
  type TransactionResponse,
} from "../../lib/api";

type LoadState =
  | { kind: "loading" }
  | {
      kind: "ok";
      accounts: AccountResponse[];
      categories: CategoryResponse[];
      transactions: TransactionResponse[];
    }
  | { kind: "error"; message: string };

export default function TransactionsScreen() {
  const [accountId, setAccountId] = useState<string>("");
  const [state, setState] = useState<LoadState>({ kind: "loading" });
  const [recategorize, setRecategorize] = useState<RecategorizeResponse | null>(null);
  const [repair, setRepair] = useState<DescriptionRepairResponse | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  async function load() {
    setState({ kind: "loading" });
    try {
      const [accounts, categories, transactions] = await Promise.all([
        getAccounts(),
        getCategories(),
        getTransactions(accountId || undefined),
      ]);
      setState({ kind: "ok", accounts, categories, transactions });
    } catch (error) {
      const messageText = error instanceof Error ? error.message : "Ledger request failed";
      setState({ kind: "error", message: messageText });
    }
  }

  useEffect(() => {
    void load();
  }, [accountId]);

  const accountNames = useMemo(() => {
    if (state.kind !== "ok") {
      return new Map<string, string>();
    }
    return new Map(state.accounts.map((account) => [account.id, account.account_name]));
  }, [state]);

  async function onCategory(row: TransactionResponse, categoryId: string) {
    try {
      await updateTransactionCategory(row.id, {
        category_id: categoryId || null,
        clear_category: categoryId === "",
      });
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not update category");
    }
  }

  async function onPreviewRecategorize() {
    try {
      setRecategorize(await previewRecategorize());
      setMessage(null);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not preview recategorization");
    }
  }

  async function onPreviewRepair() {
    try {
      setRepair(await previewDescriptionRepair());
      setMessage(null);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not preview description repair");
    }
  }

  async function onApplyRepair() {
    if (!repair || repair.applied) {
      setMessage("Preview description repair before applying it.");
      return;
    }
    if (
      !window.confirm(
        "Rewrite committed PDF descriptions from the stored file? Amounts, dates, accounts, and categories stay unchanged.",
      )
    ) {
      return;
    }
    try {
      const result = await applyDescriptionRepair();
      setRepair(result);
      setMessage(
        `Repaired ${result.changed_count} descriptions. Unchanged ${result.unchanged_count}. Unmatched ${result.unmatched_count}.`,
      );
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not repair descriptions");
    }
  }

  async function onApplyRecategorize() {
    try {
      const result = await applyRecategorize();
      setRecategorize(result);
      setMessage(
        `Categorized ${result.categorized_count}. Needs review ${result.needs_review_count}. Remain uncategorized ${result.remain_uncategorized_count}.`,
      );
      await load();
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Could not recategorize");
    }
  }

  return (
    <section className="rounded-xl border border-stone-300 bg-white p-6 shadow-sm">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h2 className="text-lg font-medium">Transactions</h2>
          <p className="mt-1 text-sm text-stone-600">
            Confirmed description repair can rewrite mixed PDF descriptions. This is not a live bank feed.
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

      <div className="mt-4 flex flex-wrap gap-2">
        <button
          className="rounded-md border border-stone-300 px-3 py-2 text-sm"
          data-testid="recategorize-preview"
          type="button"
          onClick={() => void onPreviewRecategorize()}
        >
          Preview recategorize
        </button>
        <button
          className="rounded-md bg-stone-900 px-3 py-2 text-sm text-white"
          data-testid="recategorize-apply"
          type="button"
          onClick={() => void onApplyRecategorize()}
        >
          Apply recategorize
        </button>
        <button
          className="rounded-md border border-stone-300 px-3 py-2 text-sm"
          data-testid="description-repair-preview"
          type="button"
          onClick={() => void onPreviewRepair()}
        >
          Preview description repair
        </button>
        <button
          className="rounded-md bg-stone-900 px-3 py-2 text-sm text-white"
          data-testid="description-repair-apply"
          type="button"
          onClick={() => void onApplyRepair()}
        >
          Apply description repair
        </button>
      </div>
      {repair && (
        <p className="mt-2 text-sm text-stone-700" data-testid="description-repair-summary">
          Repair candidates {repair.candidate_count}. Would change {repair.changed_count}. Unchanged{" "}
          {repair.unchanged_count}. Unmatched {repair.unmatched_count}.
        </p>
      )}
      {recategorize && (
        <p className="mt-2 text-sm text-stone-700" data-testid="recategorize-summary">
          Candidates {recategorize.candidate_count}. Would categorize {recategorize.categorized_count}.
          Needs review {recategorize.needs_review_count}. Remain uncategorized{" "}
          {recategorize.remain_uncategorized_count}.
        </p>
      )}
      {message && <p className="mt-2 text-sm text-stone-700">{message}</p>}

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
                <th className="py-2 pr-4 font-medium">Merchant</th>
                <th className="py-2 pr-4 font-medium">Account</th>
                <th className="py-2 pr-4 font-medium">Amount</th>
                <th className="py-2 pr-4 font-medium">Currency</th>
                <th className="py-2 pr-4 font-medium">Category</th>
                <th className="py-2 font-medium">Source</th>
              </tr>
            </thead>
            <tbody>
              {state.transactions.map((row) => (
                <tr key={row.id} className="border-b border-stone-100">
                  <td className="py-2 pr-4 whitespace-nowrap">{row.transaction_date}</td>
                  <td className="py-2 pr-4">{row.description_original}</td>
                  <td className="py-2 pr-4">{row.merchant_normalized ?? "—"}</td>
                  <td className="py-2 pr-4">{accountNames.get(row.account_id) ?? row.account_id}</td>
                  <td className="py-2 pr-4 font-mono" data-testid="transaction-amount">
                    {row.amount}
                  </td>
                  <td className="py-2 pr-4">{row.currency}</td>
                  <td className="py-2 pr-4">
                    <select
                      className="rounded-md border border-stone-300 bg-white px-2 py-1"
                      data-testid="transaction-category"
                      value={row.category_id ?? ""}
                      onChange={(event) => void onCategory(row, event.target.value)}
                    >
                      <option value="">Uncategorized</option>
                      {state.categories.map((category) => (
                        <option key={category.id} value={category.id}>
                          {category.name}
                        </option>
                      ))}
                    </select>
                  </td>
                  <td className="py-2">{row.categorization_source ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
