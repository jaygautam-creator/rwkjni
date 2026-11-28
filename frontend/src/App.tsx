import { lazy, Suspense, useCallback, useState } from 'react'
import { fetchMeta } from './api/client'
import { AsyncView, Spinner } from './components/AsyncView'
import { ErrorBoundary } from './components/ErrorBoundary'
import { MethodologyDrawer } from './components/MethodologyDrawer'
import { useAsync } from './hooks/useAsync'
import type { AccuracySettings } from './views/Accuracy'

// Each view is its own chunk, so the charting code is only fetched when needed.
const Accuracy = lazy(() => import('./views/Accuracy').then((m) => ({ default: m.Accuracy })))
const Correction = lazy(() => import('./views/Correction').then((m) => ({ default: m.Correction })))
const DayAhead = lazy(() => import('./views/DayAhead').then((m) => ({ default: m.DayAhead })))
const Horizon = lazy(() => import('./views/Horizon').then((m) => ({ default: m.Horizon })))

const TABS = ['Day-Ahead View', 'Forecast Accuracy', 'Horizon Analysis', 'Bias Correction'] as const
type Tab = (typeof TABS)[number]

export default function App() {
  const [tab, setTab] = useState<Tab>('Day-Ahead View')
  const [showMethodology, setShowMethodology] = useState(false)
  // Held here so selections survive tab switches.
  const [date, setDate] = useState('2026-01-15')
  const [accuracy, setAccuracy] = useState<AccuracySettings>({ mode: 'decision', horizon: 24 })
  const meta = useAsync(fetchMeta)
  const closeMethodology = useCallback(() => setShowMethodology(false), [])

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto max-w-7xl px-4 pt-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold tracking-tight text-slate-900">WindSight</h1>
              <p className="text-sm text-slate-500">
                Day-ahead wind forecast backtest · GB national wind · Decisions made in January 2026
                (delivery 2 Jan – 1 Feb 2026)
              </p>
            </div>
            <button
              type="button"
              onClick={() => setShowMethodology(true)}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 shadow-sm hover:bg-slate-100"
            >
              Methodology
            </button>
          </div>
          <nav className="mt-4 flex flex-wrap gap-x-4 gap-y-2 sm:gap-x-6">
            {TABS.map((name) => (
              <button
                key={name}
                type="button"
                aria-current={tab === name ? 'page' : undefined}
                onClick={() => setTab(name)}
                className={`whitespace-nowrap border-b-2 pb-2 text-xs font-medium sm:text-sm ${
                  tab === name
                    ? 'border-blue-600 text-blue-700'
                    : 'border-transparent text-slate-500 hover:text-slate-800'
                }`}
              >
                {name}
              </button>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto max-w-7xl px-4 py-6">
        <p className="mb-4 rounded-lg border border-blue-200 bg-blue-50 px-3 py-2 text-xs text-blue-900">
          Historical replay: each day shows the forecast available at the 11:00 decision deadline the
          day before, compared with what the wind actually generated.
        </p>
        <ErrorBoundary key={tab}>
          <Suspense fallback={<Spinner />}>
            {tab === 'Day-Ahead View' && (
              <AsyncView state={meta}>
                {(data) => <DayAhead meta={data} date={date} onDateChange={setDate} />}
              </AsyncView>
            )}
            {tab === 'Forecast Accuracy' && (
              <Accuracy
                settings={accuracy}
                onChange={setAccuracy}
                onOpenCorrection={() => {
                  setTab('Bias Correction')
                  window.scrollTo(0, 0)
                }}
              />
            )}
            {tab === 'Horizon Analysis' && <Horizon />}
            {tab === 'Bias Correction' && <Correction />}
          </Suspense>
        </ErrorBoundary>
      </main>
      {showMethodology && <MethodologyDrawer meta={meta.data} onClose={closeMethodology} />}
    </div>
  )
}
