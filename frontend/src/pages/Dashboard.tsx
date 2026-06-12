import { usePortfolio } from '../api/hooks'
import { fmtMoney, fmtSigned, plClass } from '../api/format'
import PositionsTable from '../components/PositionsTable'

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
  const { data, isPending, isError, error } = usePortfolio()

  if (isPending) {
    return <p className="microlabel animate-pulse">Loading portfolio…</p>
  }
  if (isError) {
    return (
      <div className="border border-down/40 bg-down/5 px-5 py-4 text-sm text-down">
        Portfolio unavailable: {error.message}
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
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="font-display text-lg font-bold tracking-tight">Positions</h2>
          <span className="microlabel">
            Market value {fmtMoney(data.total_market_value)}
          </span>
        </div>
        <PositionsTable positions={data.positions} />
      </section>
    </div>
  )
}
