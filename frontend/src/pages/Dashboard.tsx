import { usePortfolio, useResetAccount } from '../api/hooks'
import { fmtMoney, fmtSigned, plClass } from '../api/format'
import PositionsTable from '../components/PositionsTable'
import { DelayNote, StaleBadge } from '../components/StaleBadge'

function ResetButton() {
  const reset = useResetAccount()
  return (
    <button
      onClick={() => {
        if (
          window.confirm(
            'Reset account? This wipes all positions and history and restores cash to $100,000. There is no undo.',
          )
        ) {
          reset.mutate()
        }
      }}
      disabled={reset.isPending}
      className="microlabel border border-ink-700 px-3 py-1.5 transition-colors hover:border-down hover:!text-down disabled:opacity-40"
    >
      {reset.isPending ? 'Resetting…' : 'Reset account'}
    </button>
  )
}

function SummaryCard({
  label,
  value,
  tone,
  className = '',
}: {
  label: string
  value: string
  tone?: string
  className?: string
}) {
  return (
    <div className={`border border-ink-700 bg-ink-900 px-5 py-4 ${className}`}>
      <div className="microlabel">{label}</div>
      <div className={`num mt-1 text-2xl font-medium ${tone ?? ''}`}>{value}</div>
    </div>
  )
}

export default function Dashboard() {
  const { data, isPending, error } = usePortfolio()

  if (isPending) {
    return <p className="microlabel animate-pulse">Loading portfolio…</p>
  }
  if (!data) {
    // initial load failed; background failures keep last data + toast
    return (
      <div className="border border-down/40 bg-down/5 px-5 py-4 text-sm text-down">
        Portfolio unavailable: {error?.message ?? 'unknown error'}
      </div>
    )
  }

  return (
    <div className="space-y-8">
      <div className="grid gap-px sm:grid-cols-3">
        <SummaryCard
          label="Total value"
          value={fmtMoney(data.total_value)}
          className="rise rise-1"
        />
        <SummaryCard
          label="Cash"
          value={fmtMoney(data.cash_balance)}
          className="rise rise-2"
        />
        <SummaryCard
          label="Unrealized P&L"
          value={fmtSigned(data.total_unrealized_pl)}
          tone={plClass(data.total_unrealized_pl)}
          className="rise rise-3"
        />
      </div>

      <section className="rise rise-3">
        <div className="mb-3 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <h2 className="font-display text-lg font-bold tracking-tight">Positions</h2>
            {data.stale && <StaleBadge />}
          </div>
          <div className="flex items-center gap-4">
            <span className="microlabel">
              Market value {fmtMoney(data.total_market_value)}
            </span>
            <ResetButton />
          </div>
        </div>
        <PositionsTable positions={data.positions} />
      </section>

      <DelayNote />
    </div>
  )
}
