import { Link } from 'react-router-dom'
import { NumberTicker } from '@/components/ui/number-ticker'

export function SummaryPanel({ runId, summary }: { runId: string; summary: Record<string, any> }) {
  const facts: Array<[number, string]> = [
    [summary.total_papers || 0, 'papers read'],
    [summary.gaps_found || 0, 'gaps found'],
    [summary.opportunities_found || 0, 'opportunities'],
  ]
  return (
    <section className="flex flex-wrap items-center justify-between gap-6 rounded-3xl ember-edge bg-card p-6" role="status">
      <h2 className="text-2xl">Your report is ready</h2>
      <dl className="flex flex-wrap gap-8">
        {facts.map(([value, name]) => (
          <div key={name} className="flex flex-col-reverse">
            <dt className="text-[15px]">{name}</dt>
            <dd>{value ? <NumberTicker value={value} className="font-display text-4xl font-bold tracking-tight" /> : <span className="font-display text-4xl font-bold">0</span>}</dd>
          </div>
        ))}
      </dl>
      {summary.ready_for_report && <Link to={`/workspace?run_id=${runId}`} className="btn btn-primary">Open the report</Link>}
    </section>
  )
}
