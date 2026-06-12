import { useState } from 'react'

import { usePlaceOrder } from '../api/hooks'
import { fmtMoney, fmtPrice } from '../api/format'
import type { Side } from '../api/types'

export default function OrderForm({
  symbol,
  price,
}: {
  symbol: string
  price: string
}) {
  const [side, setSide] = useState<Side>('BUY')
  const [quantityRaw, setQuantityRaw] = useState('1')
  const order = usePlaceOrder()

  const quantity = Number.parseInt(quantityRaw, 10)
  const validQuantity = Number.isInteger(quantity) && quantity > 0
  // display-only estimate (spec D5); the fill uses the backend's price
  const estimate = validQuantity ? quantity * Number(price) : 0

  const sideButton = (s: Side) =>
    `flex-1 py-2 microlabel !text-xs transition-colors border ${
      side === s
        ? s === 'BUY'
          ? 'border-up bg-up/10 !text-up'
          : 'border-down bg-down/10 !text-down'
        : 'border-ink-700 hover:border-ink-500'
    }`

  return (
    <form
      className="space-y-4 border border-ink-700 bg-ink-900 p-4"
      onSubmit={(e) => {
        e.preventDefault()
        if (validQuantity) order.mutate({ symbol, side, quantity })
      }}
    >
      <div className="microlabel">Market order</div>
      <div className="flex gap-2">
        <button type="button" className={sideButton('BUY')} onClick={() => setSide('BUY')}>
          Buy
        </button>
        <button type="button" className={sideButton('SELL')} onClick={() => setSide('SELL')}>
          Sell
        </button>
      </div>

      <label className="block">
        <span className="microlabel">Quantity (whole shares)</span>
        <input
          type="number"
          min={1}
          step={1}
          value={quantityRaw}
          onChange={(e) => setQuantityRaw(e.target.value)}
          className="num mt-1 w-full border border-ink-700 bg-ink-850 px-3 py-2 text-sm outline-none focus:border-accent"
        />
      </label>

      <div className="flex items-baseline justify-between border-t border-ink-800 pt-3">
        <span className="microlabel">
          Est. {side === 'BUY' ? 'cost' : 'proceeds'} @ {fmtPrice(price)}
        </span>
        <span className="num text-lg">{fmtMoney(String(estimate))}</span>
      </div>

      <button
        type="submit"
        disabled={!validQuantity || order.isPending}
        className="w-full border border-accent bg-accent/10 py-2.5 font-display text-sm font-bold uppercase tracking-widest text-accent transition-colors hover:bg-accent hover:text-ink-950 disabled:cursor-not-allowed disabled:opacity-40"
      >
        {order.isPending ? 'Placing…' : `${side} ${validQuantity ? quantity : '—'} ${symbol}`}
      </button>

      {order.isSuccess && (
        <div className="border border-up/40 bg-up/5 px-3 py-2 text-sm text-up">
          Filled: {order.data.side} {order.data.quantity} {order.data.symbol} @{' '}
          <span className="num">{fmtPrice(order.data.price)}</span> · total{' '}
          <span className="num">{fmtMoney(order.data.total)}</span>
        </div>
      )}
      {order.isError && (
        <div className="border border-down/40 bg-down/5 px-3 py-2 text-sm text-down">
          Rejected: {order.error.message}
        </div>
      )}
    </form>
  )
}
