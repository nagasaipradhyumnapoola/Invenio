import { useQuery } from '@tanstack/react-query'
import { Check, Loader2, X } from 'lucide-react'
import recorded from '@/data/recordedTest.json'
import { capitalise } from '@/components/discovery/types'
import { Notice, OutLink, Page } from '@/components/ui/kit'
import { runRediscovery, type RediscoveryResult } from '@/lib/api'
import { useSessionStore } from '@/store/useSessionStore'

function Case({ record }: { record: RediscoveryResult }) {
  const { llmProvider, llmApiKey } = useSessionStore()
  const c = record.case
  const run = useQuery({
    queryKey: ['rediscovery', c.id],
    queryFn: () => runRediscovery(c.id, llmProvider !== 'none' && llmApiKey ? { provider: llmProvider, key: llmApiKey } : undefined),
    enabled: false,
    retry: false,
    staleTime: Infinity,
    gcTime: Infinity,
  })
  const result = run.data ?? record
  const usedAi = Object.values(result.agent_basis).includes('llm')

  return (
    <li className="grid gap-6 border-t py-8 md:grid-cols-[9rem_minmax(0,1fr)]">
      <div className="font-display text-5xl font-medium tabular-nums">{c.cutoff_year}</div>
      <div className="min-w-0">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <h2 className="text-2xl">{capitalise(c.topic)}</h2>
            <p className="mt-1 text-muted-foreground">Still to come: {c.breakthrough.charAt(0).toLowerCase() + c.breakthrough.slice(1)} ({c.breakthrough_year})</p>
          </div>
          <span className={`inline-flex items-center gap-1.5 rounded-full px-4 py-1.5 font-semibold ${result.passed ? 'bg-own text-own-foreground' : 'border border-ember/60'}`}>
            {result.passed ? <Check className="size-4" strokeWidth={3} /> : <X className="size-4" strokeWidth={3} />}
            {result.passed ? 'Found it' : 'Missed'}
          </span>
        </div>

        <p className="mt-4 text-lg">
          {result.rank ? <>Ranked <strong>{result.matched_field}</strong> number {result.rank}.</> : 'Never reached the right field.'}{' '}
          <span className="text-muted-foreground">Five random picks would pass {Math.round(result.chance_of_passing_randomly * 100)}% of the time.</span>
        </p>
        <ol className="mt-3 flex flex-wrap gap-2" aria-label="Top five fields">
          {result.top_fields.map((f, i) => (
            <li key={f} className={`rounded-full px-3 py-1 text-[15px] font-medium ${f === result.matched_field ? 'bg-own text-own-foreground' : 'bg-muted'}`}>{i + 1}. {f}</li>
          ))}
        </ol>

        {result.evidence.length > 0 && (
          <ul className="mt-5 space-y-2 text-[15px]">
            {result.evidence.slice(0, 3).map((p) => (
              <li key={p.url} className="grid grid-cols-[3rem_1fr] gap-2">
                <span className="font-semibold tabular-nums">{p.year}</span>
                <span><OutLink href={p.url} className="!text-foreground">{p.title}</OutLink></span>
              </li>
            ))}
          </ul>
        )}
        {result.future_terms.length > 0 && <p className="mt-3 font-semibold text-destructive">Used words from the future: {result.future_terms.join(', ')}</p>}

        <div className="mt-5 flex flex-wrap items-center gap-4">
          <button type="button" className="btn btn-plain" disabled={run.isFetching} onClick={() => run.refetch()}>
            {run.isFetching && <Loader2 className="size-4 animate-spin" />}
            {run.isFetching ? 'Searching old papers, up to a minute' : 'Run it live'}
          </button>
          <span className="text-[15px] text-muted-foreground">
            {run.data ? `Your live run, ${usedAi ? 'with AI' : 'rules only'}` : `Recorded ${recorded.recorded}, rules only`}
          </span>
        </div>
        {run.error && !run.isFetching && <div className="mt-3"><Notice tone="error">{run.error.message}</Notice></div>}
      </div>
    </li>
  )
}

export function TimeTest() {
  const results = recorded.results as RediscoveryResult[]
  const passed = results.filter((r) => r.passed).length
  return (
    <Page
      title="Would it have seen it coming?"
      intro={`We hide every paper after a chosen year and ask the agents about a topic. They pass if the field behind the real breakthrough is in their top five. Recorded score: ${passed} of ${results.length}.`}
    >
      <div className="mb-8 max-w-3xl ember-edge rounded-2xl bg-card p-6">
        <h2 className="text-xl">Read the score with care</h2>
        <p className="mt-1">
          The list of fields and the rules that match topics to problems were written today, by people who know how these stories end,
          and we picked these six cases ourselves. AI models know the ending too. A pass shows the evidence was there and reached the top five. It does not prove
          anyone would have made the discovery.
        </p>
      </div>
      <ul>{results.map((r) => <Case key={r.case.id} record={r} />)}</ul>
    </Page>
  )
}
