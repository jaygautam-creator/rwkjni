import { Component, type ReactNode } from 'react'

/**
 * Stops a render or lazy-load failure from blanking the whole app. A view's code chunk can fail
 * to load if the page was left open across a redeploy; reloading fetches the new files.
 */
export class ErrorBoundary extends Component<{ children: ReactNode }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div role="alert" className="rounded-xl border border-red-200 bg-red-50 p-4 shadow-sm">
        <p className="font-semibold text-red-800">This view could not be displayed</p>
        <p className="text-sm text-red-700">The app may have been updated. Reload to continue.</p>
        <button
          type="button"
          onClick={() => window.location.reload()}
          className="mt-3 rounded-lg bg-red-700 px-3 py-1.5 text-sm font-medium text-white hover:bg-red-800"
        >
          Reload page
        </button>
      </div>
    )
  }
}
