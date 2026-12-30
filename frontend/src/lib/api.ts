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

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${apiBaseUrl}${path}`);
  const body = (await response.json()) as T;
  if (!response.ok) {
    throw new Error(`${path} returned ${response.status}: ${JSON.stringify(body)}`);
  }
  return body;
}

export function getHealth(): Promise<HealthResponse> {
  return getJson<HealthResponse>("/health");
}

export function getReadiness(): Promise<ReadinessResponse> {
  return getJson<ReadinessResponse>("/health/ready");
}

export function getAccounts(): Promise<AccountResponse[]> {
  return getJson<AccountResponse[]>("/accounts");
}

export function getTransactions(accountId?: string): Promise<TransactionResponse[]> {
  const query = accountId ? `?account_id=${encodeURIComponent(accountId)}` : "";
  return getJson<TransactionResponse[]>(`/transactions${query}`);
}
