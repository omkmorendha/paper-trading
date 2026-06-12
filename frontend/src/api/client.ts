import type {
  Account,
  HistoryRange,
  OHLCBar,
  OrderRequest,
  Portfolio,
  Quote,
  SymbolMatch,
  Transaction,
  TransactionsPage,
} from './types'

export class ApiError extends Error {
  status: number

  constructor(status: number, detail: string) {
    super(detail)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`/api${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    let detail = `request failed (${res.status})`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      // non-JSON error body; keep the generic message
    }
    throw new ApiError(res.status, detail)
  }
  return res.json() as Promise<T>
}

export const api = {
  quote: (symbol: string) => request<Quote>(`/quotes/${encodeURIComponent(symbol)}`),
  history: (symbol: string, range: HistoryRange) =>
    request<OHLCBar[]>(`/quotes/${encodeURIComponent(symbol)}/history?range=${range}`),
  search: (q: string) => request<SymbolMatch[]>(`/search?q=${encodeURIComponent(q)}`),
  portfolio: () => request<Portfolio>('/portfolio'),
  placeOrder: (order: OrderRequest) =>
    request<Transaction>('/orders', { method: 'POST', body: JSON.stringify(order) }),
  transactions: (limit: number, offset: number) =>
    request<TransactionsPage>(`/transactions?limit=${limit}&offset=${offset}`),
  resetAccount: () => request<Account>('/account/reset', { method: 'POST' }),
}
