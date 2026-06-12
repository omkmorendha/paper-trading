import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'

import { useSymbolSearch } from '../api/hooks'

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value)
  useEffect(() => {
    const t = setTimeout(() => setDebounced(value), ms)
    return () => clearTimeout(t)
  }, [value, ms])
  return debounced
}

export default function SymbolSearch() {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const debounced = useDebounced(query, 300)
  const { data: matches } = useSymbolSearch(debounced)
  const navigate = useNavigate()
  const rootRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (!rootRef.current?.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('mousedown', onClick)
    return () => document.removeEventListener('mousedown', onClick)
  }, [])

  const select = (symbol: string) => {
    setQuery('')
    setOpen(false)
    navigate(`/trade/${symbol}`)
  }

  return (
    <div ref={rootRef} className="relative max-w-md">
      <div className="flex items-center border border-ink-700 bg-ink-900 focus-within:border-accent">
        <span className="microlabel pl-3">Find</span>
        <input
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setOpen(true)
          }}
          onFocus={() => setOpen(true)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && matches?.length) select(matches[0].symbol)
            if (e.key === 'Escape') setOpen(false)
          }}
          placeholder="ticker or company name…"
          className="num w-full bg-transparent px-3 py-2.5 text-sm outline-none placeholder:text-ink-500"
        />
      </div>
      {open && query.trim() && (matches?.length ?? 0) > 0 && (
        <ul className="absolute z-10 mt-1 w-full border border-ink-700 bg-ink-850 shadow-xl shadow-black/40">
          {matches!.map((m) => (
            <li key={m.symbol}>
              <button
                onClick={() => select(m.symbol)}
                className="flex w-full items-baseline gap-3 px-3 py-2 text-left hover:bg-ink-800"
              >
                <span className="num w-16 shrink-0 font-medium text-accent">
                  {m.symbol}
                </span>
                <span className="truncate text-sm text-ink-300">{m.name}</span>
                <span className="microlabel ml-auto shrink-0">{m.exchange}</span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
