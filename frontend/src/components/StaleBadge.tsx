export function StaleBadge({ fetchedAt }: { fetchedAt?: string }) {
  return (
    <span
      className="microlabel border border-accent/50 bg-accent/10 px-2 py-0.5 !text-accent"
      title="Market data provider unreachable — showing the last cached price."
    >
      Stale{fetchedAt ? ` · as of ${new Date(fetchedAt).toLocaleTimeString()}` : ''}
    </span>
  )
}

export function DelayNote() {
  return (
    <p className="microlabel !text-ink-500">
      Prices delayed ~15 min (Yahoo Finance) · quotes refresh every 60s
    </p>
  )
}
