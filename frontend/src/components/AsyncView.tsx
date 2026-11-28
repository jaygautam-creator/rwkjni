import type { ReactNode } from 'react'
import type { AsyncState } from '../hooks/useAsync'

export function Spinner() {
  return (
    <div role="status" className="flex justify-center py-16">
      <span className="size-8 animate-spin rounded-full border-4 border-slate-200 border-t-blue-600" />
      <span className="sr-only">Loading</span>
    </div>
  )
}

function ErrorCard({ error, onRetry }: { error: Error; onRetry: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 shadow-sm">
      <p className="font-semibold text-red-800">Could not load data</p>
      <p className="text-sm text-red-700">{error.message}</p>
      <button
        type="button"
        onClick={onRetry}
        className="mt-3 rounded-lg bg-red-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-800"
      >
        Retry
      </button>
    </div>
  )
}

export function AsyncView<T>({ state, children }: {
  state: AsyncState<T>
  children: (data: T) => ReactNode
}) {
  if (state.error) return <ErrorCard error={state.error} onRetry={state.retry} />
  if (state.data === undefined) return <Spinner />
  return (
    <div className={state.loading ? 'opacity-50 transition-opacity' : ''} aria-busy={state.loading}>
      {children(state.data)}
    </div>
  )
}
