import { useState } from 'react'
import { Link } from 'react-router-dom'

import { useTransactions } from '../api/hooks'
import { fmtMoney, fmtPrice } from '../api/format'

const PAGE_SIZE = 25

export default function History() {
  const [offset, setOffset] = useState(0)
  const { data, isPending, error } = useTransactions(PAGE_SIZE, offset)

  if (isPending) {
    return <p className="microlabel animate-pulse">Loading history…</p>
  }
  if (!data) {
    // initial load failed; background failures keep last data + toast
    return (
      <div className="border border-down/40 bg-down/5 px-5 py-4 text-sm text-down">
        History unavailable: {error?.message ?? 'unknown error'}
      </div>
    )
  }

  const pageStart = data.total === 0 ? 0 : data.offset + 1
  const pageEnd = Math.min(data.offset + data.items.length, data.total)

  return (
    <div className="space-y-4">
      <div className="flex items-baseline justify-between">
        <h1 className="font-display text-lg font-bold tracking-tight">
          Transaction history
        </h1>
        <span className="microlabel">
          {pageStart}–{pageEnd} of {data.total}
        </span>
      </div>

      {data.total === 0 ? (
        <div className="border border-dashed border-ink-700 px-6 py-12 text-center">
          <p className="microlabel">No transactions yet</p>
          <p className="mt-2 text-sm text-ink-300">
            Fills land here, newest first. Start on the{' '}
            <Link to="/trade" className="text-accent hover:underline">
              trade desk
            </Link>
            .
          </p>
        </div>
      ) : (
        <div className="overflow-x-auto border border-ink-700">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-ink-700 bg-ink-850 text-left">
                <th className="microlabel px-4 py-3 font-semibold">Executed</th>
                <th className="microlabel px-4 py-3 font-semibold">Side</th>
                <th className="microlabel px-4 py-3 font-semibold">Symbol</th>
                <th className="microlabel px-4 py-3 text-right font-semibold">Qty</th>
                <th className="microlabel px-4 py-3 text-right font-semibold">Price</th>
                <th className="microlabel px-4 py-3 text-right font-semibold">Total</th>
              </tr>
            </thead>
            <tbody>
              {data.items.map((t) => (
                <tr
                  key={t.id}
                  className="border-b border-ink-800 last:border-0 hover:bg-ink-850/60"
                >
                  <td className="num px-4 py-3 text-ink-300">
                    {new Date(t.executed_at).toLocaleString()}
                  </td>
                  <td
                    className={`px-4 py-3 font-display text-xs font-bold uppercase tracking-widest ${
                      t.side === 'BUY' ? 'text-up' : 'text-down'
                    }`}
                  >
                    {t.side}
                  </td>
                  <td className="px-4 py-3">
                    <Link
                      to={`/trade/${t.symbol}`}
                      className="num font-medium text-accent hover:underline"
                    >
                      {t.symbol}
                    </Link>
                  </td>
                  <td className="num px-4 py-3 text-right">{t.quantity}</td>
                  <td className="num px-4 py-3 text-right">{fmtPrice(t.price)}</td>
                  <td className="num px-4 py-3 text-right">{fmtMoney(t.total)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="flex justify-end gap-2">
        <button
          onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
          disabled={offset === 0}
          className="microlabel border border-ink-700 px-4 py-2 transition-colors hover:border-ink-500 disabled:cursor-not-allowed disabled:opacity-40"
        >
          ← Newer
        </button>
        <button
          onClick={() => setOffset(offset + PAGE_SIZE)}
          disabled={offset + PAGE_SIZE >= data.total}
          className="microlabel border border-ink-700 px-4 py-2 transition-colors hover:border-ink-500 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Older →
        </button>
      </div>
    </div>
  )
}
