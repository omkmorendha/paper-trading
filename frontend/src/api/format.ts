// Display-only formatting of Money strings (spec D5: no client-side money
// math except display estimates).

const usd = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
})

const usd4 = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  minimumFractionDigits: 2,
  maximumFractionDigits: 4,
})

export function fmtMoney(value: string): string {
  return usd.format(Number(value))
}

export function fmtPrice(value: string): string {
  return usd4.format(Number(value))
}

export function fmtPct(value: string): string {
  const n = Number(value)
  return `${n >= 0 ? '+' : ''}${n.toFixed(2)}%`
}

export function fmtSigned(value: string): string {
  const n = Number(value)
  return `${n < 0 ? '-' : '+'}${usd.format(Math.abs(n))}`
}

export function plClass(value: string): string {
  const n = Number(value)
  if (n > 0) return 'text-emerald-400'
  if (n < 0) return 'text-rose-400'
  return 'text-slate-400'
}
