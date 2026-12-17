// Hooks for data shared by both sports (data sources and licences).
import { useQuery } from '@tanstack/react-query'
import { apiGet } from './client'
import type { DataSource } from './types'

export function useSources() {
  return useQuery({
    queryKey: ['sources'],
    queryFn: ({ signal }) => apiGet<DataSource[]>('/sources', {}, signal),
    staleTime: 60 * 60_000,
  })
}
