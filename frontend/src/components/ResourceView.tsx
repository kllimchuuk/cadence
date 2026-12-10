import type { ReactNode } from 'react'
import type { ResourceState } from '../lib/useApiResource'

interface ResourceViewProps<TData> {
  state: ResourceState<TData>
  children: (data: TData) => ReactNode
}

export function ResourceView<TData>({
  state,
  children,
}: ResourceViewProps<TData>) {
  if (state.status === 'loading') {
    return <p className="text-sm text-muted-foreground">Loading...</p>
  }

  if (state.status === 'error') {
    return <p className="text-sm text-destructive">{state.message}</p>
  }

  return <>{children(state.data)}</>
}
