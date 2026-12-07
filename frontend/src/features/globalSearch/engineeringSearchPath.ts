import { paths } from '@/layouts/navigation'

export function engineeringSearchPath(query: string): string {
  return `${paths.engineeringSearch}?${new URLSearchParams({ q: query.trim() })}`
}
