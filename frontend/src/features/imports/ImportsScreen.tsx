import { FormEvent, useEffect, useMemo, useState } from "react";

import {
  applyImportMapping,
  commitImport,
  getAccounts,
  getCategories,
  getImportPreview,
  getImports,
  updateImportRow,
  uploadCsv,
  uploadPdf,
  type AccountResponse,
  type CategoryResponse,
  type CsvMappingRequest,
  type ImportBatchResponse,
  type ImportRowResponse,
} from "../../lib/api";

type AmountMode = "signed" | "debit_credit";

type MappingState = {
  transaction_date: string;
  booking_date: string;
  description: string;
  amount: string;
  debit: string;
  credit: string;
  currency: string;
  source_reference: string;
  date_format: "YYYY-MM-DD" | "DD/MM/YYYY";
  decimal_separator: "." | ",";
};

const emptyMapping: MappingState = {
  transaction_date: "",
  booking_date: "",
  description: "",
  amount: "",
  debit: "",
  credit: "",
  currency: "",
  source_reference: "",
  date_format: "YYYY-MM-DD",
  decimal_separator: ".",
};

export default function ImportsScreen() {
  const [accounts, setAccounts] = useState<AccountResponse[]>([]);
  const [categories, setCategories] = useState<CategoryResponse[]>([]);
  const [history, setHistory] = useState<ImportBatchResponse[]>([]);
  const [accountId, setAccountId] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [batch, setBatch] = useState<ImportBatchResponse | null>(null);
  const [rows, setRows] = useState<ImportRowResponse[]>([]);
  const [amountMode, setAmountMode] = useState<AmountMode>("signed");
  const [mapping, setMapping] = useState<MappingState>(emptyMapping);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const headers = batch?.inspection?.headers ?? [];

  async function refreshHistory() {
    const [nextAccounts, nextCategories, nextHistory] = await Promise.all([
      getAccounts(),
      getCategories(),
      getImports(),
    ]);
    setAccounts(nextAccounts);
    setCategories(nextCategories);
    setHistory(nextHistory);
    if (!accountId && nextAccounts[0]) {
      setAccountId(nextAccounts[0].id);
    }
  }

  useEffect(() => {
    void refreshHistory().catch((caught: unknown) => {
      setError(caught instanceof Error ? caught.message : "Could not load imports");
    });
  }, []);

  const categoryNames = useMemo(
    () => new Map(categories.map((category) => [category.id, category.name])),
    [categories],
  );

  async function onUpload(event: FormEvent) {
    event.preventDefault();
    if (!file || !accountId) {
      setError("Choose an account and a CSV or PDF file");
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const isPdf = file.name.toLowerCase().endsWith(".pdf");
      if (isPdf) {
        const preview = await uploadPdf(accountId, file);
        setBatch(preview.batch);
        setRows(preview.rows);
        setMessage(
          preview.batch.reused
            ? "This PDF was already imported for the selected account."
            : "PDF parsed. Review page references, warnings, and extracted text before commit.",
        );
      } else {
        const uploaded = await uploadCsv(accountId, file);
        setBatch(uploaded);
        setRows([]);
        setMapping({
          ...emptyMapping,
          transaction_date: uploaded.inspection?.headers[0] ?? "",
          description: uploaded.inspection?.headers[1] ?? "",
          amount: uploaded.inspection?.headers[2] ?? "",
        });
        setMessage(
          uploaded.reused
            ? "This file was already imported for the selected account."
            : "CSV inspected. Confirm the column mapping, date format, and decimal separator.",
        );
        if (uploaded.status !== "uploaded") {
          const preview = await getImportPreview(uploaded.id);
          setBatch(preview.batch);
          setRows(preview.rows);
        }
      }
      await refreshHistory();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed");
    } finally {
      setBusy(false);
    }
  }

  async function onMap(event: FormEvent) {
    event.preventDefault();
    if (!batch) {
      return;
    }
    const payload: CsvMappingRequest = {
      transaction_date: mapping.transaction_date,
      description: mapping.description,
      date_format: mapping.date_format,
      decimal_separator: mapping.decimal_separator,
      booking_date: mapping.booking_date || null,
      currency: mapping.currency || null,
      source_reference: mapping.source_reference || null,
    };
    if (amountMode === "signed") {
      payload.amount = mapping.amount;
    } else {
      payload.debit = mapping.debit;
      payload.credit = mapping.credit;
    }
    setBusy(true);
    setError(null);
    try {
      const preview = await applyImportMapping(batch.id, payload);
      setBatch(preview.batch);
      setRows(preview.rows);
      setMessage("Preview ready. Review warnings, assign categories, then commit.");
      await refreshHistory();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Mapping failed");
    } finally {
      setBusy(false);
    }
  }

  async function onCategory(row: ImportRowResponse, categoryId: string, saveRule = false) {
    if (!batch) {
      return;
    }
    try {
      const updated = await updateImportRow(batch.id, row.id, {
        category_id: categoryId || null,
        clear_category: categoryId === "",
        save_rule: saveRule && categoryId !== "",
      });
      setRows((current) => current.map((item) => (item.id === updated.id ? updated : item)));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update category");
    }
  }

  async function onReview(row: ImportRowResponse, reviewStatus: string) {
    if (!batch) {
      return;
    }
    try {
      const updated = await updateImportRow(batch.id, row.id, { review_status: reviewStatus });
      setRows((current) => current.map((item) => (item.id === updated.id ? updated : item)));
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not update row");
    }
  }

  async function onCommit() {
    if (!batch) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const result = await commitImport(batch.id);
      setBatch(result.batch);
      setMessage(
        `Committed ${result.imported_count} rows. Skipped ${result.skipped_duplicate_count} duplicates or excluded rows.`,
      );
      const preview = await getImportPreview(batch.id);
      setRows(preview.rows);
      await refreshHistory();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Commit failed");
    } finally {
      setBusy(false);
    }
  }

  function columnSelect(
    label: string,
    value: string,
    onChange: (value: string) => void,
    optional = false,
  ) {
    return (
      <label className="text-sm text-stone-600">
        {label}
        <select
          className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2 text-stone-900"
          value={value}
          onChange={(event) => onChange(event.target.value)}
        >
          {optional && <option value="">Not mapped</option>}
          {headers.map((header) => (
            <option key={header} value={header}>
              {header}
            </option>
          ))}
        </select>
      </label>
    );
  }

  return (
    <section className="rounded-xl border border-stone-300 bg-white p-6 shadow-sm">
      <h2 className="text-lg font-medium">Imports</h2>
      <p className="mt-1 text-sm text-stone-600">
        Manual CSV and PDF import. This is not a live bank feed.
      </p>

      <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={onUpload}>
        <label className="text-sm text-stone-600">
          Account
          <select
            className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2"
            data-testid="import-account"
            value={accountId}
            onChange={(event) => setAccountId(event.target.value)}
          >
            {accounts.map((account) => (
              <option key={account.id} value={account.id}>
                {account.account_name}
              </option>
            ))}
          </select>
        </label>
        <label className="text-sm text-stone-600">
          Statement file (CSV or PDF)
          <input
            className="mt-1 block w-full text-sm"
            data-testid="import-file"
            type="file"
            accept=".csv,text/csv,.pdf,application/pdf"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
        </label>
        <button
          className="rounded-md bg-stone-900 px-3 py-2 text-sm text-white sm:col-span-2"
          data-testid="import-upload"
          disabled={busy}
          type="submit"
        >
          Upload statement
        </button>
      </form>

      {batch?.pdf_context && (
        <div className="mt-6" data-testid="import-pdf-context">
          <h3 className="font-medium">Extracted PDF text</h3>
          <p className="mt-1 text-sm text-stone-600">
            Read-only reference when the layout needs review. Do not edit here; correct rows in
            the preview table.
          </p>
          {batch.pdf_context.reconciliation && (
            <p className="mt-2 text-sm text-stone-700">
              Movements total: {batch.pdf_context.reconciliation.movements_total ?? "—"}
              {batch.pdf_context.reconciliation.balances_reconcile === false && (
                <span className="ml-2 text-amber-800">Balance mismatch flagged</span>
              )}
            </p>
          )}
          <pre className="mt-3 max-h-48 overflow-auto rounded-md border border-stone-200 bg-stone-50 p-3 text-xs text-stone-800">
            {batch.pdf_context.extracted_text.slice(0, 8000)}
          </pre>
        </div>
      )}

      {batch?.inspection && (
        <div className="mt-6" data-testid="import-inspection">
          <h3 className="font-medium">Inspection</h3>
          <p className="mt-1 text-sm text-stone-600">
            {batch.original_filename}: {batch.inspection.row_count} rows, encoding{" "}
            {batch.inspection.encoding}, delimiter{" "}
            {batch.inspection.delimiter === "\t" ? "tab" : batch.inspection.delimiter}
          </p>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead>
                <tr>
                  {batch.inspection.headers.map((header) => (
                    <th key={header} className="py-2 pr-4 font-medium text-stone-500">
                      {header}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {batch.inspection.sample_rows.map((sample, index) => (
                  <tr key={index} className="border-t border-stone-100">
                    {sample.map((cell, cellIndex) => (
                      <td key={cellIndex} className="py-2 pr-4">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {batch && batch.status !== "committed" && headers.length > 0 && (
        <form className="mt-6 grid gap-3 sm:grid-cols-2" onSubmit={onMap} data-testid="import-mapping">
          {columnSelect("Transaction date", mapping.transaction_date, (value) =>
            setMapping((current) => ({ ...current, transaction_date: value })),
          )}
          {columnSelect(
            "Booking date",
            mapping.booking_date,
            (value) => setMapping((current) => ({ ...current, booking_date: value })),
            true,
          )}
          {columnSelect("Description", mapping.description, (value) =>
            setMapping((current) => ({ ...current, description: value })),
          )}
          <label className="text-sm text-stone-600">
            Amount layout
            <select
              className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2"
              value={amountMode}
              onChange={(event) => setAmountMode(event.target.value as AmountMode)}
            >
              <option value="signed">Signed amount</option>
              <option value="debit_credit">Debit and credit</option>
            </select>
          </label>
          {amountMode === "signed"
            ? columnSelect("Amount", mapping.amount, (value) =>
                setMapping((current) => ({ ...current, amount: value })),
              )
            : (
              <>
                {columnSelect("Debit", mapping.debit, (value) =>
                  setMapping((current) => ({ ...current, debit: value })),
                )}
                {columnSelect("Credit", mapping.credit, (value) =>
                  setMapping((current) => ({ ...current, credit: value })),
                )}
              </>
            )}
          {columnSelect(
            "Currency",
            mapping.currency,
            (value) => setMapping((current) => ({ ...current, currency: value })),
            true,
          )}
          <label className="text-sm text-stone-600">
            Date format
            <select
              className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2"
              data-testid="import-date-format"
              value={mapping.date_format}
              onChange={(event) =>
                setMapping((current) => ({
                  ...current,
                  date_format: event.target.value as "YYYY-MM-DD" | "DD/MM/YYYY",
                }))
              }
            >
              <option value="YYYY-MM-DD">YYYY-MM-DD</option>
              <option value="DD/MM/YYYY">DD/MM/YYYY</option>
            </select>
          </label>
          <label className="text-sm text-stone-600">
            Decimal separator
            <select
              className="mt-1 block w-full rounded-md border border-stone-300 bg-white px-3 py-2"
              data-testid="import-decimal-separator"
              value={mapping.decimal_separator}
              onChange={(event) =>
                setMapping((current) => ({
                  ...current,
                  decimal_separator: event.target.value as "." | ",",
                }))
              }
            >
              <option value=".">Dot</option>
              <option value=",">Comma</option>
            </select>
          </label>
          <button
            className="rounded-md bg-stone-900 px-3 py-2 text-sm text-white sm:col-span-2"
            data-testid="import-map"
            disabled={busy}
            type="submit"
          >
            Preview mapped rows
          </button>
        </form>
      )}

      {rows.length > 0 && (
        <div className="mt-6" data-testid="import-preview">
          <div className="flex items-center justify-between gap-3">
            <h3 className="font-medium">Preview</h3>
            {batch?.status !== "committed" && (
              <button
                className="rounded-md bg-stone-900 px-3 py-2 text-sm text-white"
                data-testid="import-commit"
                disabled={busy}
                type="button"
                onClick={() => void onCommit()}
              >
                Commit accepted rows
              </button>
            )}
          </div>
          <div className="mt-3 overflow-x-auto">
            <table className="min-w-full text-left text-sm">
              <thead className="border-b border-stone-200 text-stone-500">
                <tr>
                  <th className="py-2 pr-3 font-medium">Row</th>
                  {batch?.source_type === "pdf" && (
                    <th className="py-2 pr-3 font-medium">Page</th>
                  )}
                  <th className="py-2 pr-3 font-medium">Date</th>
                  <th className="py-2 pr-3 font-medium">Description</th>
                  <th className="py-2 pr-3 font-medium">Merchant</th>
                  <th className="py-2 pr-3 font-medium">Amount</th>
                  <th className="py-2 pr-3 font-medium">Currency</th>
                  <th className="py-2 pr-3 font-medium">Category</th>
                  <th className="py-2 pr-3 font-medium">Status</th>
                  <th className="py-2 font-medium">Warnings</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id} className="border-b border-stone-100 align-top">
                    <td className="py-2 pr-3">{row.source_row_number}</td>
                    {batch?.source_type === "pdf" && (
                      <td className="py-2 pr-3">{row.source_page ?? "—"}</td>
                    )}
                    <td className="py-2 pr-3 whitespace-nowrap">{row.transaction_date ?? "—"}</td>
                    <td className="py-2 pr-3">{row.description_original ?? "—"}</td>
                    <td className="py-2 pr-3" data-testid="import-preview-merchant">
                      {row.merchant_normalized ?? "—"}
                    </td>
                    <td className="py-2 pr-3 font-mono" data-testid="import-preview-amount">
                      {row.amount ?? "—"}
                    </td>
                    <td className="py-2 pr-3">{row.currency ?? "—"}</td>
                    <td className="py-2 pr-3">
                      <select
                        className="rounded-md border border-stone-300 bg-white px-2 py-1"
                        data-testid="import-preview-category"
                        value={row.category_id ?? ""}
                        disabled={batch?.status === "committed"}
                        onChange={(event) => void onCategory(row, event.target.value)}
                      >
                        <option value="">Uncategorized</option>
                        {categories.map((category) => (
                          <option key={category.id} value={category.id}>
                            {category.name}
                          </option>
                        ))}
                      </select>
                      {row.categorization_source && (
                        <div className="mt-1 text-xs text-stone-500">
                          {row.categorization_source}
                          {row.categorization_confidence
                            ? ` · ${row.categorization_confidence}`
                            : ""}
                        </div>
                      )}
                      {batch?.status !== "committed" && row.category_id && (
                        <button
                          className="mt-1 block text-xs underline"
                          type="button"
                          onClick={() => void onCategory(row, row.category_id ?? "", true)}
                        >
                          Save rule for this merchant
                        </button>
                      )}
                      {row.category_id && (
                        <span className="sr-only">{categoryNames.get(row.category_id)}</span>
                      )}
                    </td>
                    <td className="py-2 pr-3">
                      <div>{row.review_status}</div>
                      {batch?.status !== "committed" && row.duplicate_status === "similar" && (
                        <div className="mt-1 flex gap-1">
                          <button
                            className="text-xs underline"
                            type="button"
                            onClick={() => void onReview(row, "accepted")}
                          >
                            Accept
                          </button>
                          <button
                            className="text-xs underline"
                            type="button"
                            onClick={() => void onReview(row, "excluded")}
                          >
                            Exclude
                          </button>
                        </div>
                      )}
                      {batch?.status !== "committed" && row.review_status === "invalid" && (
                        <button
                          className="mt-1 text-xs underline"
                          type="button"
                          onClick={() => void onReview(row, "excluded")}
                        >
                          Exclude
                        </button>
                      )}
                    </td>
                    <td className="py-2 text-stone-600">{row.warnings.join("; ") || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {error && (
        <p className="mt-4 text-red-700" data-testid="import-error">
          {error}
        </p>
      )}
      {message && (
        <p className="mt-4 text-stone-700" data-testid="import-message">
          {message}
        </p>
      )}

      <div className="mt-8">
        <h3 className="font-medium">Import history</h3>
        {history.length === 0 ? (
          <p className="mt-2 text-sm text-stone-600">No imports yet.</p>
        ) : (
          <ul className="mt-2 space-y-2 text-sm" data-testid="import-history">
            {history.map((item) => (
              <li key={item.id} className="rounded-md border border-stone-200 px-3 py-2">
                {item.original_filename ?? item.id} · {item.status} · {item.row_count} rows ·
                imported {item.imported_count}
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}
