import { useEffect, useState } from 'react'

export type ResourceState<TData> =
  | { status: 'loading' }
  | { status: 'error'; message: string }
  | { status: 'ready'; data: TData }

export function useApiResource<TData>(
  load: () => Promise<TData>,
): ResourceState<TData> {
  const [state, setState] = useState<ResourceState<TData>>({
    status: 'loading',
  })

  useEffect(() => {
    let active = true
    load()
      .then((data) => {
        if (active) setState({ status: 'ready', data })
      })
      .catch((error: unknown) => {
        if (active) {
          setState({
            status: 'error',
            message:
              error instanceof Error ? error.message : 'Something went wrong',
          })
        }
      })
    return () => {
      active = false
    }
  }, [load])

  return state
}
