// All money fields arrive as JSON strings (backend serializes Decimal as
// string — spec D5). Treat them as opaque; format with Intl.NumberFormat.
export type Money = string

export type Side = 'BUY' | 'SELL'

export interface Quote {
  symbol: string
  price: Money
  prev_close: Money
  change: Money
  change_pct: Money
  stale: boolean
  fetched_at: string
}

export interface OHLCBar {
  timestamp: string
  open: Money
  high: Money
  low: Money
  close: Money
}

export type HistoryRange = '1d' | '5d' | '1mo' | '6mo' | '1y' | '5y'
export const HISTORY_RANGES: HistoryRange[] = ['1d', '5d', '1mo', '6mo', '1y', '5y']

export interface SymbolMatch {
  symbol: string
  name: string
  exchange: string
}

export interface Position {
  symbol: string
  quantity: number
  avg_cost: Money
  current_price: Money
  market_value: Money
  unrealized_pl: Money
  unrealized_pl_pct: Money
}

export interface Portfolio {
  cash_balance: Money
  total_market_value: Money
  total_unrealized_pl: Money
  total_value: Money
  stale: boolean
  positions: Position[]
}

export interface OrderRequest {
  symbol: string
  side: Side
  quantity: number
}

export interface Transaction {
  id: number
  symbol: string
  side: Side
  quantity: number
  price: Money
  total: Money
  executed_at: string
}

export interface TransactionsPage {
  items: Transaction[]
  total: number
  limit: number
  offset: number
}

export interface Account {
  id: number
  cash_balance: Money
  created_at: string
}
