import {
  MutationCache,
  QueryCache,
  QueryClient,
  useMutation,
  useQuery,
  useQueryClient,
} from '@tanstack/react-query'

import { notify } from '../components/Toaster'
import { api } from './client'
import type { HistoryRange, OrderRequest } from './types'

// Quotes are cached server-side for 60s; polling faster buys nothing (spec:
// Key flows — quote serving).
export const POLL_MS = 60_000

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: { retry: 1, staleTime: 30_000 },
  },
  queryCache: new QueryCache({
    // initial-load errors render inline; background refetch failures would
    // otherwise be invisible, so they surface as toasts
    onError: (error, query) => {
      if (query.state.data !== undefined) notify(error.message)
    },
  }),
  mutationCache: new MutationCache({
    // mutations with their own inline error display opt out via meta
    onError: (error, _vars, _ctx, mutation) => {
      if (!mutation.meta?.silentToast) notify(error.message)
    },
  }),
})

export function useQuote(symbol: string | undefined) {
  return useQuery({
    queryKey: ['quote', symbol],
    queryFn: () => api.quote(symbol!),
    enabled: !!symbol,
    refetchInterval: POLL_MS,
  })
}

export function useHistory(symbol: string | undefined, range: HistoryRange) {
  return useQuery({
    queryKey: ['history', symbol, range],
    queryFn: () => api.history(symbol!, range),
    enabled: !!symbol,
  })
}

export function useSymbolSearch(q: string) {
  return useQuery({
    queryKey: ['search', q],
    queryFn: () => api.search(q),
    enabled: q.trim().length > 0,
    placeholderData: (prev) => prev,
    // Typeahead degrades silently on provider outage (spec: outage table)
    retry: false,
  })
}

export function usePortfolio() {
  return useQuery({
    queryKey: ['portfolio'],
    queryFn: api.portfolio,
    refetchInterval: POLL_MS,
  })
}

export function useTransactions(limit: number, offset: number) {
  return useQuery({
    queryKey: ['transactions', limit, offset],
    queryFn: () => api.transactions(limit, offset),
    placeholderData: (prev) => prev,
  })
}

export function usePlaceOrder() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (order: OrderRequest) => api.placeOrder(order),
    meta: { silentToast: true }, // OrderForm shows rejections inline
    onSuccess: () => {
      client.invalidateQueries({ queryKey: ['portfolio'] })
      client.invalidateQueries({ queryKey: ['transactions'] })
    },
  })
}

export function useResetAccount() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: api.resetAccount,
    onSuccess: () => client.invalidateQueries(),
  })
}
