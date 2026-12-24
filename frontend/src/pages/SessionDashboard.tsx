import { useEffect, useRef, useState } from 'react'
import { Download } from 'lucide-react'
import { useSearchParams } from 'react-router-dom'
import { IdeaDetail } from '@/components/discovery/IdeaDetail'
import { IdeaMap } from '@/components/discovery/IdeaMap'
import { AgentReasoning, AgentStrip, currentAgent, type View } from '@/components/discovery/Reasoning'
import { TopicForm } from '@/components/discovery/TopicForm'
import { capitalise, type Discovery } from '@/components/discovery/types'
import { BlurFade } from '@/components/ui/blur-fade'
import { Empty, EclipseMark, Notice } from '@/components/ui/kit'
import { LightRays } from '@/components/ui/light-rays'
import { MagicCard } from '@/components/ui/magic-card'
import { NumberTicker } from '@/components/ui/number-ticker'
import { buildBibtex, downloadText } from '@/lib/download'
import { useSessionStore } from '@/store/useSessionStore'

const EXAMPLES: Array<{ topic: string; year: number | null }> = [
  { topic: 'machine learning', year: 1955 },
  { topic: 'solid-state batteries', year: null },
  { topic: 'computer security', year: 1990 },
  { topic: 'large language models', year: null },
]

function Results({ discovery }: { discovery: Discovery }) {
  const { selectedPossibilityId, setSelectedPossibility, packages } = useSessionStore()
  const detail = useRef<HTMLDivElement>(null)
  const ideas = discovery.possibilities
  const selected = ideas.find((i) => i.id === selectedPossibilityId) || ideas[0]
  const topic = discovery.seed_topic
  const fileName = topic.replace(/\W+/g, '_')

  const select = (id: string) => {
    setSelectedPossibility(id)
    // Below this width the detail sits under the list, out of sight
    if (window.matchMedia('(max-width: 1023px)').matches) detail.current?.scrollIntoView({ behavior: 'smooth' })
  }

  return (
    <div className="space-y-10">
      {discovery.source_warnings.map((w) => <Notice key={w}>{w}</Notice>)}

      <BlurFade>
        <section className="grid gap-6 lg:grid-cols-[1.4fr_1fr] lg:items-end">
          <div>
            <h1 className="text-4xl sm:text-5xl">
              {ideas.length
                ? `${capitalise(ideas[0].target_domain)} may already know what ${topic} needs`
                : `No field held up for ${topic}`}
            </h1>
            {discovery.problem_frame && (
              <p className="mt-4 text-lg">
                What {topic} is stuck on:{' '}
                {discovery.problem_frame.needs.map((n, i) => (
                  <span key={n.function}>{i > 0 && ' '}<mark className="box-decoration-clone px-1">{n.statement}</mark></span>
                ))}
              </p>
            )}
          </div>
          <dl className="grid grid-cols-3 gap-4 lg:justify-self-end">
            {[
              [discovery.rejected_candidates.length + ideas.length, 'fields checked'],
              [ideas.length, 'kept'],
              [discovery.rejected_candidates.length, 'rejected'],
            ].map(([value, name]) => (
              <div key={name} className="flex flex-col-reverse">
                <dt className="text-[15px] text-muted-foreground">{name}</dt>
                <dd>
                  <span className="sr-only">{value}</span>
                  <span aria-hidden="true">
                    {value ? <NumberTicker value={Number(value)} className="font-display text-5xl font-medium tracking-tight text-foreground" /> : <span className="font-display text-5xl font-medium">0</span>}
                  </span>
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </BlurFade>

      {ideas.length === 0 ? (
        <Empty title="Nothing had enough evidence">
          Every field was rejected; the reasons are below. Try a broader topic{discovery.max_year ? ' or a later year' : ''}.
        </Empty>
      ) : (
        <div className="grid items-start gap-10 lg:grid-cols-[19rem_minmax(0,1fr)] 2xl:grid-cols-[35rem_minmax(0,1fr)]">
          <IdeaMap topic={topic} year={discovery.max_year} ideas={ideas} selectedId={selected?.id} onSelect={select} />
          <div ref={detail} className="min-w-0 scroll-mt-20">{selected && <IdeaDetail idea={selected} discovery={discovery} />}</div>
        </div>
      )}

      {discovery.rejected_candidates.length > 0 && (
        <details className="rounded-2xl border px-5 py-3">
          <summary className="cursor-pointer font-semibold">
            {discovery.rejected_candidates.length} rejected {discovery.rejected_candidates.length === 1 ? 'field' : 'fields'}, and why
          </summary>
          <ul className="mt-3 space-y-2 pb-2 text-[15px]">
            {discovery.rejected_candidates.map((r, i) => (
              <li key={i}><span className="font-semibold">{capitalise(r.domain)}.</span> <span className="text-muted-foreground">{r.reason}</span></li>
            ))}
          </ul>
        </details>
      )}

      <div className="flex flex-wrap gap-3">
        <button type="button" className="btn btn-plain" onClick={() => downloadText(`${fileName}.md`, packages?.reportPackage?.markdown_content || '', 'text/markdown')}>
          <Download className="size-4" /> Download report
        </button>
        <button type="button" className="btn btn-plain" onClick={() => downloadText(`${fileName}.bib`, buildBibtex(packages?.researchPackage?.papers || [], topic))}>
          <Download className="size-4" /> Download references
        </button>
      </div>
    </div>
  )
}

export function SessionDashboard() {
  const { query, maxYear, loading, errorMessage, radarResult, chainSteps, savedSessions, loadSession } = useSessionStore()
  const [params, setParams] = useSearchParams()

  // The landing page hands a topic over in the address
  const asked = params.get('topic')
  useEffect(() => {
    if (!asked) return
    const year = Number(params.get('year')) || null
    setParams({}, { replace: true })
    if (!useSessionStore.getState().loading) loadSession(asked, { maxYear: year })
  }, [asked, params, setParams, loadSession])

  // Until someone picks an agent, follow whoever is working, then show the result
  const [picked, setPicked] = useState<View | null>(null)
  useEffect(() => {
    if (loading) setPicked(null)
  }, [loading])

  const start = (topic: string, year: number | null) => loadSession(topic, { maxYear: year })
  const discovery = radarResult as Discovery | null
  const blank = !loading && !discovery
  const steps = loading ? chainSteps : discovery?.execution_chain || []
  const ready = !loading && Boolean(discovery)
  const view = picked ?? (ready ? 'result' : currentAgent(steps))

  return (
    <div className="mx-auto w-full max-w-[90rem] space-y-10 pb-24">
      {blank && <LightRays className="!fixed" count={5} color="rgba(214, 120, 78, 0.13)" blur={48} speed={18} length="75vh" />}
      {blank && (
        <header className="relative pt-4 sm:pt-12">
          <EclipseMark className="h-20 sm:h-28" />
          <h1 className="mt-6 max-w-3xl text-4xl sm:text-6xl">What are you researching?</h1>
          <p className="mt-4 max-w-2xl text-lg text-muted-foreground">
            Five agents look for the same problem already solved in another field, then suggest what new field could grow from it.
          </p>
        </header>
      )}

      <div className="relative max-w-4xl">
        <TopicForm key={`${query}|${maxYear}`} initialTopic={query} initialYear={maxYear} busy={loading} onSubmit={start} />
      </div>

      {errorMessage && <Notice tone="error">{errorMessage}</Notice>}
      {!blank && steps.length > 0 && <AgentStrip steps={steps} view={view} ready={ready} onPick={setPicked} />}
      {!blank && view !== 'result' && <AgentReasoning key={view} agentId={view} steps={steps} ready={ready} onPick={setPicked} />}

      {blank && (
        <div className="relative grid max-w-4xl gap-5 sm:grid-cols-2">
          {[
            { title: 'Try one of these', rows: EXAMPLES },
            { title: 'Your recent topics', rows: savedSessions.slice(0, 5).map((s) => ({ topic: s.topic, year: s.maxYear })) },
          ].filter((g) => g.rows.length).map((group) => (
            <MagicCard key={group.title} className="rounded-3xl" gradientColor="#242424" gradientFrom="#e0925c" gradientTo="#b9483a">
            <section className="p-6">
              <h2 className="mb-2 text-xl">{group.title}</h2>
              <ul>
                {group.rows.map((row) => (
                  <li key={row.topic + row.year}>
                    <button type="button" onClick={() => start(row.topic, row.year)} className="flex min-h-11 w-full items-center justify-between gap-4 border-t text-left hover:text-ember">
                      <span className="font-medium">{capitalise(row.topic)}</span>
                      <span className="text-muted-foreground">{row.year ? `up to ${row.year}` : 'today'}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </section>
            </MagicCard>
          ))}
        </div>
      )}

      {ready && discovery && view === 'result' && <Results discovery={discovery} />}
    </div>
  )
}
