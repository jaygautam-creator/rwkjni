import { useCallback, useEffect, useState } from 'react'

type Loader<T> = (signal: AbortSignal) => Promise<T>

interface Result<T> {
  loader: Loader<T>
  attempt: number
  data?: T
  error?: Error
}

export interface AsyncState<T> {
  /** Last successful data; kept while a newer request is in flight. */
  data?: T
  error?: Error
  loading: boolean
  retry: () => void
}

/** Run `loader` whenever its identity changes (memoise it with useCallback). */
export function useAsync<T>(loader: Loader<T>): AsyncState<T> {
  const [attempt, setAttempt] = useState(0)
  const [result, setResult] = useState<Result<T>>()

  useEffect(() => {
    const controller = new AbortController()
    loader(controller.signal).then(
      (data) => {
        if (!controller.signal.aborted) setResult({ loader, attempt, data })
      },
      (error: Error) => {
        if (!controller.signal.aborted) setResult({ loader, attempt, error })
      },
    )
    return () => controller.abort()
  }, [loader, attempt])

  const retry = useCallback(() => setAttempt((n) => n + 1), [])
  const loading = result?.loader !== loader || result.attempt !== attempt
  return { data: result?.data, error: loading ? undefined : result?.error, loading, retry }
}
