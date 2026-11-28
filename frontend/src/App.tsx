import { useCallback, useState } from 'react'
import { fetchMeta } from './api/client'
import { AsyncView } from './components/AsyncView'
import { MethodologyDrawer } from './components/MethodologyDrawer'
import { useAsync } from './hooks/useAsync'
import { Accuracy, type AccuracySettings } from './views/Accuracy'
import { DayAhead } from './views/DayAhead'
import { Horizon } from './views/Horizon'

const TABS = ['Day-Ahead View', 'Forecast Accuracy', 'Horizon Analysis'] as const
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
                Day-ahead wind forecast intelligence · GB national wind · January 2026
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
          <nav className="mt-4 flex gap-6 overflow-x-auto">
            {TABS.map((name) => (
              <button
                key={name}
                type="button"
                aria-current={tab === name ? 'page' : undefined}
                onClick={() => setTab(name)}
                className={`whitespace-nowrap border-b-2 pb-2 text-sm font-medium ${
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
        {tab === 'Day-Ahead View' && (
          <AsyncView state={meta}>
            {(data) => <DayAhead meta={data} date={date} onDateChange={setDate} />}
          </AsyncView>
        )}
        {tab === 'Forecast Accuracy' && <Accuracy settings={accuracy} onChange={setAccuracy} />}
        {tab === 'Horizon Analysis' && <Horizon />}
      </main>
      {showMethodology && <MethodologyDrawer meta={meta.data} onClose={closeMethodology} />}
    </div>
  )
}
