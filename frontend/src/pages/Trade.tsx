import { useState } from 'react'
import { useParams } from 'react-router-dom'

import { useHistory, useQuote } from '../api/hooks'
import { fmtPct, fmtPrice, fmtSigned, plClass } from '../api/format'
import { HISTORY_RANGES, type HistoryRange } from '../api/types'
import OrderForm from '../components/OrderForm'
import PriceChart from '../components/PriceChart'
import { DelayNote, StaleBadge } from '../components/StaleBadge'
import SymbolSearch from '../components/SymbolSearch'

function QuotePanel({ symbol }: { symbol: string }) {
  const { data: quote, isPending, error } = useQuote(symbol)
  const [range, setRange] = useState<HistoryRange>('1mo')
  const history = useHistory(symbol, range)

  if (isPending) {
    return <p className="microlabel animate-pulse">Loading {symbol}…</p>
  }
  if (!quote) {
    // initial load failed; background failures keep last data + toast
    return (
      <div className="border border-down/40 bg-down/5 px-5 py-4 text-sm text-down">
        {error?.message ?? 'quote unavailable'}
      </div>
    )
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[1fr_320px]">
      <div className="space-y-4">
        <div className="rise rise-1 flex flex-wrap items-baseline gap-x-4 gap-y-1">
          <h1 className="num text-3xl font-semibold">{quote.symbol}</h1>
          <span className="num text-3xl">{fmtPrice(quote.price)}</span>
          <span className={`num text-lg ${plClass(quote.change)}`}>
            {fmtSigned(quote.change)} ({fmtPct(quote.change_pct)})
          </span>
          {quote.stale && <StaleBadge fetchedAt={quote.fetched_at} />}
        </div>

        <div className="rise rise-2 border border-ink-700 bg-ink-900 p-3">
          <div className="mb-2 flex gap-1">
            {HISTORY_RANGES.map((r) => (
              <button
                key={r}
                onClick={() => setRange(r)}
                className={`num px-2.5 py-1 text-xs transition-colors ${
                  range === r
                    ? 'bg-accent text-ink-950'
                    : 'text-ink-400 hover:text-paper'
                }`}
              >
                {r}
              </button>
            ))}
          </div>
          {history.isPending ? (
            <div className="flex h-80 items-center justify-center">
              <span className="microlabel animate-pulse">Loading chart…</span>
            </div>
          ) : history.isError ? (
            <div className="flex h-80 items-center justify-center">
              <span className="text-sm text-down">{history.error.message}</span>
            </div>
          ) : (
            <PriceChart bars={history.data} />
          )}
        </div>
      </div>

      <div className="rise rise-3">
        <OrderForm symbol={quote.symbol} price={quote.price} />
      </div>
    </div>
  )
}

export default function Trade() {
  const { symbol } = useParams()

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="grow">
          <SymbolSearch />
        </div>
        <DelayNote />
      </div>
      {symbol ? (
        <QuotePanel symbol={symbol.toUpperCase()} />
      ) : (
        <div className="border border-dashed border-ink-700 px-6 py-16 text-center">
          <p className="microlabel">Trade desk</p>
          <p className="mt-2 text-sm text-ink-300">
            Search a ticker or company name above to pull a quote.
          </p>
        </div>
      )}
    </div>
  )
}
