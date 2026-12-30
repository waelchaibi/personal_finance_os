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
  is_active: boolean;
};

export type CategoryResponse = {
  id: string;
  name: string;
};

export type TransactionResponse = {
  id: string;
  account_id: string;
  transaction_date: string;
  booking_date: string | null;
  description_original: string;
  amount: string;
  currency: string;
  transaction_type: string;
  is_internal_transfer: boolean;
  status: string;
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
  update: { category_id?: string | null; review_status?: string; clear_category?: boolean },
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
