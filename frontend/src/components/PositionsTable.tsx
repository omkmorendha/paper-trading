import { Link } from 'react-router-dom'

import { fmtMoney, fmtPct, fmtPrice, fmtSigned, plClass } from '../api/format'
import type { Position } from '../api/types'

export default function PositionsTable({ positions }: { positions: Position[] }) {
  if (positions.length === 0) {
    return (
      <div className="border border-dashed border-ink-700 px-6 py-12 text-center">
        <p className="microlabel">No open positions</p>
        <p className="mt-2 text-sm text-ink-300">
          Find a symbol on the{' '}
          <Link to="/trade" className="text-accent hover:underline">
            trade desk
          </Link>{' '}
          to place your first order.
        </p>
      </div>
    )
  }

  return (
    <div className="overflow-x-auto border border-ink-700">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-ink-700 bg-ink-850 text-left">
            <th className="microlabel px-4 py-3 font-semibold">Symbol</th>
            <th className="microlabel px-4 py-3 text-right font-semibold">Qty</th>
            <th className="microlabel px-4 py-3 text-right font-semibold">Avg cost</th>
            <th className="microlabel px-4 py-3 text-right font-semibold">Price</th>
            <th className="microlabel px-4 py-3 text-right font-semibold">Mkt value</th>
            <th className="microlabel px-4 py-3 text-right font-semibold">P&L</th>
            <th className="microlabel px-4 py-3 text-right font-semibold">P&L %</th>
          </tr>
        </thead>
        <tbody>
          {positions.map((p) => (
            <tr
              key={p.symbol}
              className="border-b border-ink-800 last:border-0 hover:bg-ink-850/60"
            >
              <td className="px-4 py-3">
                <Link
                  to={`/trade/${p.symbol}`}
                  className="num font-medium text-accent hover:underline"
                >
                  {p.symbol}
                </Link>
              </td>
              <td className="num px-4 py-3 text-right">{p.quantity}</td>
              <td className="num px-4 py-3 text-right">{fmtPrice(p.avg_cost)}</td>
              <td className="num px-4 py-3 text-right">{fmtPrice(p.current_price)}</td>
              <td className="num px-4 py-3 text-right">{fmtMoney(p.market_value)}</td>
              <td className={`num px-4 py-3 text-right ${plClass(p.unrealized_pl)}`}>
                {fmtSigned(p.unrealized_pl)}
              </td>
              <td className={`num px-4 py-3 text-right ${plClass(p.unrealized_pl_pct)}`}>
                {fmtPct(p.unrealized_pl_pct)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
