export const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

export type HealthResponse = {
  status: string;
};

export type ReadinessResponse = {
  status: string;
  database: string;
};

export type AccountResponse = {
  id: string;
  institution_name: string;
  account_name: string;
  account_type: string;
  currency: string;
  masked_external_reference: string | null;
  opening_balance: string | null;
  opening_balance_as_of: string | null;
  is_active: boolean;
};

export type CategoryResponse = {
  id: string;
  name: string;
};

export type TransactionResponse = {
  id: string;
  account_id: string;
  import_batch_id: string | null;
  transaction_date: string;
  booking_date: string | null;
  description_original: string;
  merchant_normalized: string | null;
  amount: string;
  currency: string;
  transaction_type: string;
  category_id: string | null;
  is_internal_transfer: boolean;
  status: string;
  categorization_source: string | null;
  categorization_confidence: string | null;
};

export type ImportPdfReconciliation = {
  opening_balance: string | null;
  closing_balance: string | null;
  movements_total: string | null;
  balances_reconcile: boolean | null;
  warnings: string[];
};

export type ImportPdfContext = {
  extracted_text: string;
  reconciliation: ImportPdfReconciliation | null;
};

export type ImportInspection = {
  encoding: string;
  delimiter: string;
  headers: string[];
  sample_rows: string[][];
  row_count: number;
};

export type ImportBatchResponse = {
  id: string;
  account_id: string;
  document_id: string | null;
  source_type: string;
  adapter_name: string | null;
  status: string;
  row_count: number;
  imported_count: number;
  skipped_duplicate_count: number;
  invalid_count: number;
  error_summary: string | null;
  detected_encoding: string | null;
  detected_delimiter: string | null;
  original_filename: string | null;
  reused: boolean;
  inspection: ImportInspection | null;
  pdf_context: ImportPdfContext | null;
  created_at: string;
};

export type ImportRowResponse = {
  id: string;
  import_batch_id: string;
  source_row_number: number;
  raw_cells: string[];
  transaction_date: string | null;
  booking_date: string | null;
  description_original: string | null;
  amount: string | null;
  currency: string | null;
  source_reference: string | null;
  category_id: string | null;
  merchant_normalized: string | null;
  categorization_source: string | null;
  categorization_confidence: string | null;
  warnings: string[];
  duplicate_status: string;
  similar_transaction_id: string | null;
  review_status: string;
  source_page: number | null;
  source_snippet: string | null;
  extraction_quality: string | null;
};

export type ImportPreviewResponse = {
  batch: ImportBatchResponse;
  rows: ImportRowResponse[];
};

export type CsvMappingRequest = {
  transaction_date: string;
  booking_date?: string | null;
  description: string;
  amount?: string | null;
  debit?: string | null;
  credit?: string | null;
  currency?: string | null;
  source_reference?: string | null;
  date_format: "YYYY-MM-DD" | "DD/MM/YYYY";
  decimal_separator: "." | ",";
  thousands_separator?: "" | "." | "," | " ";
};

async function readBody(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) {
    return null;
  }
  try {
    return JSON.parse(text) as unknown;
  } catch {
    return text;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`, init);
  const body = await readBody(response);
  if (!response.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body
        ? JSON.stringify((body as { detail: unknown }).detail)
        : JSON.stringify(body);
    throw new Error(`${path} returned ${response.status}: ${detail}`);
  }
  return body as T;
}

export type AnalyticsWarning = {
  code: string;
  message: string;
};

export type AnalyticsFilters = {
  date_from: string | null;
  date_to: string | null;
  account_id: string | null;
  include_pending: boolean;
  date_field: string;
  currency: string | null;
};

export type BalanceResponse = {
  kind: string;
  amount: string | null;
  currency: string | null;
  as_of: string | null;
  source: string | null;
  reliability: string;
};

export type AccountBalanceResponse = {
  account_id: string;
  account_name: string;
  currency: string;
  recorded_balance: BalanceResponse;
  calculated_balance: BalanceResponse;
  displayed_balance: BalanceResponse;
};

export type OverviewResponse = {
  filters: AnalyticsFilters;
  income: string | null;
  expenses: string | null;
  net_cash_flow: string | null;
  transaction_count: number;
  excluded_transfer_count: number;
  accounts: AccountBalanceResponse[];
  consolidated_balance: BalanceResponse;
  freshness: {
    last_committed_import_at: string | null;
    last_statement_date: string | null;
    source_label: string;
  };
  warnings: AnalyticsWarning[];
};

export type MonthlyPoint = {
  month: string;
  income: string | null;
  expenses: string | null;
  net: string | null;
  transaction_count: number;
};

export type MonthlySeriesResponse = {
  filters: AnalyticsFilters;
  months: MonthlyPoint[];
  warnings: AnalyticsWarning[];
};

export type CategorySpendResponse = {
  name: string;
  total: string;
  percent_of_expenses: string | null;
  transaction_count: number;
};

export type CategoryBreakdownResponse = {
  filters: AnalyticsFilters;
  categories: CategorySpendResponse[];
  expense_total: string | null;
  warnings: AnalyticsWarning[];
};

export type AccountAnalyticsResponse = {
  account_id: string;
  account_name: string;
  currency: string;
  income: string | null;
  expenses: string | null;
  net: string | null;
  transaction_count: number;
  excluded_transfer_count: number;
  transfer_in: string;
  transfer_out: string;
  recorded_balance: BalanceResponse;
  calculated_balance: BalanceResponse;
  displayed_balance: BalanceResponse;
};

export type AccountsAnalyticsResponse = {
  filters: AnalyticsFilters;
  accounts: AccountAnalyticsResponse[];
  consolidated_income: string | null;
  consolidated_expenses: string | null;
  consolidated_net: string | null;
  consolidated_transaction_count: number;
  consolidated_excluded_transfer_count: number;
  warnings: AnalyticsWarning[];
};

export type InsightsResponse = {
  filters: AnalyticsFilters;
  average_monthly_income: string | null;
  average_monthly_expenses: string | null;
  highest_spending_categories: CategorySpendResponse[];
  largest_transactions: Array<{
    id: string;
    account_id: string;
    transaction_date: string;
    description_original: string;
    amount: string;
    currency: string;
  }>;
  previous_period: {
    date_from: string;
    date_to: string;
    income: string | null;
    expenses: string | null;
    net: string | null;
    income_delta: string | null;
    expenses_delta: string | null;
    net_delta: string | null;
  } | null;
  monthly_spending_trend: Array<{ month: string; expenses: string | null }>;
  warnings: AnalyticsWarning[];
};

export type AnalyticsQuery = {
  dateFrom?: string;
  dateTo?: string;
  accountId?: string;
};

function analyticsQuery(query: AnalyticsQuery): string {
  const params = new URLSearchParams();
  if (query.dateFrom) {
    params.set("date_from", query.dateFrom);
  }
  if (query.dateTo) {
    params.set("date_to", query.dateTo);
  }
  if (query.accountId) {
    params.set("account_id", query.accountId);
  }
  const encoded = params.toString();
  return encoded ? `?${encoded}` : "";
}

export function getAnalyticsOverview(query: AnalyticsQuery = {}): Promise<OverviewResponse> {
  return request<OverviewResponse>(`/analytics/overview${analyticsQuery(query)}`);
}

export function getAnalyticsMonthly(query: AnalyticsQuery = {}): Promise<MonthlySeriesResponse> {
  return request<MonthlySeriesResponse>(`/analytics/monthly${analyticsQuery(query)}`);
}

export function getAnalyticsCategories(
  query: AnalyticsQuery = {},
): Promise<CategoryBreakdownResponse> {
  return request<CategoryBreakdownResponse>(`/analytics/categories${analyticsQuery(query)}`);
}

export function getAnalyticsAccounts(
  query: AnalyticsQuery = {},
): Promise<AccountsAnalyticsResponse> {
  return request<AccountsAnalyticsResponse>(`/analytics/accounts${analyticsQuery(query)}`);
}

export function getAnalyticsInsights(query: AnalyticsQuery = {}): Promise<InsightsResponse> {
  return request<InsightsResponse>(`/analytics/insights${analyticsQuery(query)}`);
}

export function getHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function getReadiness(): Promise<ReadinessResponse> {
  return request<ReadinessResponse>("/health/ready");
}

export function getAccounts(): Promise<AccountResponse[]> {
  return request<AccountResponse[]>("/accounts");
}

export function getCategories(): Promise<CategoryResponse[]> {
  return request<CategoryResponse[]>("/categories");
}

export function getTransactions(accountId?: string): Promise<TransactionResponse[]> {
  const query = accountId ? `?account_id=${encodeURIComponent(accountId)}` : "";
  return request<TransactionResponse[]>(`/transactions${query}`);
}

export function getImports(): Promise<ImportBatchResponse[]> {
  return request<ImportBatchResponse[]>("/imports");
}

export function uploadCsv(accountId: string, file: File): Promise<ImportBatchResponse> {
  const body = new FormData();
  body.append("account_id", accountId);
  body.append("file", file);
  return request<ImportBatchResponse>("/imports/csv", { method: "POST", body });
}

export function uploadPdf(accountId: string, file: File): Promise<ImportPreviewResponse> {
  const body = new FormData();
  body.append("account_id", accountId);
  body.append("file", file);
  return request<ImportPreviewResponse>("/imports/pdf", { method: "POST", body });
}

export function applyImportMapping(
  batchId: string,
  mapping: CsvMappingRequest,
): Promise<ImportPreviewResponse> {
  return request<ImportPreviewResponse>(`/imports/${batchId}/mapping`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(mapping),
  });
}

export function getImportPreview(batchId: string): Promise<ImportPreviewResponse> {
  return request<ImportPreviewResponse>(`/imports/${batchId}/rows`);
}

export function updateImportRow(
  batchId: string,
  rowId: string,
  update: {
    category_id?: string | null;
    review_status?: string;
    clear_category?: boolean;
    save_rule?: boolean;
  },
): Promise<ImportRowResponse> {
  return request<ImportRowResponse>(`/imports/${batchId}/rows/${rowId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(update),
  });
}

export function commitImport(batchId: string): Promise<{
  batch: ImportBatchResponse;
  imported_count: number;
  skipped_duplicate_count: number;
}> {
  return request(`/imports/${batchId}/commit`, { method: "POST" });
}

export type RecategorizeResponse = {
  candidate_count: number;
  categorized_count: number;
  needs_review_count: number;
  remain_uncategorized_count: number;
  skipped_protected_count: number;
};

export function previewRecategorize(): Promise<RecategorizeResponse> {
  return request<RecategorizeResponse>("/transactions/recategorize");
}

export function applyRecategorize(): Promise<RecategorizeResponse> {
  return request<RecategorizeResponse>("/transactions/recategorize", { method: "POST" });
}

export type DescriptionRepairCandidate = {
  transaction_id: string;
  import_batch_id: string;
  source_row_number: number;
  transaction_date: string;
  amount: string;
  current_description: string;
  repaired_description: string;
};

export type DescriptionRepairResponse = {
  candidate_count: number;
  changed_count: number;
  unchanged_count: number;
  unmatched_count: number;
  applied: boolean;
  candidates: DescriptionRepairCandidate[];
};

export function previewDescriptionRepair(): Promise<DescriptionRepairResponse> {
  return request<DescriptionRepairResponse>("/transactions/description-repair");
}

export function applyDescriptionRepair(): Promise<DescriptionRepairResponse> {
  return request<DescriptionRepairResponse>("/transactions/description-repair", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ confirm: true }),
  });
}

export function updateTransactionCategory(
  transactionId: string,
  update: { category_id?: string | null; clear_category?: boolean; save_rule?: boolean },
): Promise<TransactionResponse> {
  return request<TransactionResponse>(`/transactions/${transactionId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(update),
  });
}
