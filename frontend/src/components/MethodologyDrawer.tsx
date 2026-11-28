import { useEffect } from 'react'
import type { Meta } from '../api/client'

export function MethodologyDrawer({ meta, onClose }: { meta?: Meta; onClose: () => void }) {
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const sections: [string, string][] = [
    [
      'What this is',
      'A backtest of day-ahead decisions made in January 2026: each delivery day is replayed with only the forecast that was available at its decision deadline. It is not a forecast of the future, because accuracy can only be measured once the actual generation is known.',
    ],
    [
      'Decision deadline',
      meta?.decision_deadline_rule ??
        'For delivery day D, use the latest forecast published at or before 11:00 Europe/London on D-1.',
    ],
    [
      'Forecast selection',
      'Decision mode takes, for each hour, the latest forecast published at or before the deadline (a publish exactly at the deadline counts). Custom-horizon mode takes the latest forecast published at or before the target time minus the horizon. Hours with no qualifying forecast are skipped, never filled in.',
    ],
    [
      'Sign convention',
      'Error = forecast − actual, in MW. A positive error is an over-forecast: wind came in below prediction, so you are short of power.',
    ],
    [
      'Hourly and half-hourly data',
      'Forecasts are hourly and actuals half-hourly. They are compared only at the forecast start time, using the actual with exactly the same start time. Hours with no actual are dropped. Day energy totals use every available point.',
    ],
    [
      'Why the forecast runs high',
      'The likely cause is curtailment: the actuals (FUELHH) are metered output after curtailment and grid-constraint actions, while the forecast (WINDFOR) is not. This would explain why the gap widens on windy days.',
    ],
    [
      'Bias correction',
      'Corrected = a + b × forecast, never below zero, refitted for every delivery day using only days up to two days before it (results known at the 11:00 deadline), with at least 7 such days. Its figures are out-of-sample and compared with the raw forecast on identical hours. One month of data: a pilot model, not a production forecast.',
    ],
    [
      'Planning buffer',
      'The 90th and 95th percentiles of all errors, never below zero. Coverage is the share of hours whose error was within the buffer. It is measured on the same January data used to set it.',
    ],
    [
      'Error band (in-sample)',
      'The 80% band is the forecast minus the P90 and P10 errors for that hour of day, floored at zero. It is computed from the whole January dataset, including the day being shown, so it is not a test of how well it would predict new days.',
    ],
  ]

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button
        type="button"
        aria-label="Close methodology"
        onClick={onClose}
        className="absolute inset-0 bg-slate-900/30"
      />
      <aside
        role="dialog"
        aria-modal="true"
        aria-label="Methodology"
        className="relative h-full w-full max-w-md overflow-y-auto bg-white p-6 shadow-xl"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-semibold text-slate-900">Methodology</h2>
          <button
            type="button"
            autoFocus
            onClick={onClose}
            className="rounded-lg px-2 py-1 text-sm text-slate-600 hover:bg-slate-100"
          >
            Close
          </button>
        </div>
        {sections.map(([title, body]) => (
          <section key={title} className="mt-5">
            <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
            <p className="mt-1 text-sm leading-relaxed text-slate-600">{body}</p>
          </section>
        ))}
      </aside>
    </div>
  )
}
