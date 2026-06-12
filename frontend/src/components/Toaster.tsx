import { useEffect, useState } from 'react'

interface Toast {
  id: number
  message: string
}

type Listener = (toasts: Toast[]) => void

let toasts: Toast[] = []
let nextId = 1
const listeners = new Set<Listener>()

function emit() {
  for (const l of listeners) l(toasts)
}

export function notify(message: string) {
  const toast = { id: nextId++, message }
  toasts = [...toasts, toast]
  emit()
  setTimeout(() => {
    toasts = toasts.filter((t) => t.id !== toast.id)
    emit()
  }, 5000)
}

export default function Toaster() {
  const [list, setList] = useState<Toast[]>(toasts)

  useEffect(() => {
    listeners.add(setList)
    return () => {
      listeners.delete(setList)
    }
  }, [])

  if (list.length === 0) return null
  return (
    <div className="fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2">
      {list.map((t) => (
        <div
          key={t.id}
          className="rise border border-down/50 bg-ink-900 px-4 py-3 text-sm text-down shadow-xl shadow-black/50"
        >
          {t.message}
        </div>
      ))}
    </div>
  )
}
