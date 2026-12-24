import type { ReactNode } from 'react'
import { OutLink } from '@/components/ui/kit'
import { ShineBorder } from '@/components/ui/shine-border'
import { Eclipse } from './Eclipse'
import { TrendSparkline } from './TrendSparkline'
import { capitalise, plainVerdict, type Discovery, type DiscoveryPaper, type Idea } from './types'

const AXES: Array<[string, string]> = [
  ['problem_fit', 'Fits the problem'],
  ['paper_evidence', 'Paper evidence'],
  ['mechanism_specificity', 'Shared mechanism'],
  ['field_distance', 'Distance between fields'],
]

function Block({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="border-t pt-6">
      <h3 className="mb-3 text-xl">{title}</h3>
      {children}
    </section>
  )
}

function PaperList({ papers, cited }: { papers: DiscoveryPaper[]; cited?: string[] }) {
  return (
    <ul className="space-y-3">
      {papers.map((p) => (
        <li key={p.id} className="text-[15px] leading-snug">
          <OutLink href={p.url} className="!text-foreground">{p.title}</OutLink>
          <span className="block text-muted-foreground">
            {p.year ?? 'Year unknown'}
            {cited?.includes(p.id) && <mark className="ml-2 rounded px-1.5 text-foreground">cited</mark>}
          </span>
        </li>
      ))}
    </ul>
  )
}

export function IdeaDetail({ idea, discovery }: { idea: Idea; discovery: Discovery }) {
  const topic = discovery.seed_topic
  const made = idea.prediction
  const verdict = idea.skeptic_verdict
  const guessed = made?.basis !== 'llm'
  return (
    <article className="min-w-0 space-y-8">
      <div>
        <Eclipse
          key={idea.id}
          topic={capitalise(topic)}
          field={capitalise(idea.target_domain)}
          result={capitalise(idea.emergent_topic_name)}
          className="mx-auto max-w-2xl"
        />
        <h2 className="mt-6 text-3xl">{capitalise(idea.emergent_topic_name)}</h2>
        <p className="mt-2 text-lg">
          {idea.known_solution || `${capitalise(idea.target_domain)} works on the question your topic is stuck on: ${idea.problem_solved}`}
        </p>
      </div>

      {made && (
        <section className="relative rounded-3xl bg-card p-6 sm:p-8">
          <ShineBorder shineColor={['#b9483a', '#e0925c', '#8a8a8a']} duration={12} />
          <h3 className="text-2xl">{guessed ? 'A direction to try' : 'What could grow here'}</h3>
          <p className="mt-2 text-lg leading-relaxed">
            {guessed
              ? `Borrow how ${idea.target_domain} answers this, and rebuild it inside ${topic}. This is a rule-based suggestion. Add an AI key in Settings for a real prediction.`
              : made.prediction}
          </p>
          <div className="mt-6 grid gap-6 sm:grid-cols-2">
            <div>
              <h4 className="font-display text-lg font-medium">First experiment</h4>
              <p className="mt-1 leading-relaxed text-muted-foreground">{made.first_experiment}</p>
            </div>
            <div>
              <h4 className="font-display text-lg font-medium">What would prove it wrong</h4>
              <p className="mt-1 leading-relaxed text-muted-foreground">{made.falsifier}</p>
            </div>
          </div>
        </section>
      )}

      <Block title="The papers behind it">
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl bg-own-soft p-5">
            <h4 className="mb-3 font-semibold">In {topic}</h4>
            {discovery.seed_papers.length ? <PaperList papers={discovery.seed_papers.slice(0, 4)} /> : <p>No papers found for your topic.</p>}
          </div>
          <div className="rounded-2xl border bg-other-soft p-5">
            <h4 className="mb-3 font-semibold">In {idea.target_domain}</h4>
            <PaperList papers={idea.target_papers.slice(0, 5)} cited={made?.paper_ids} />
          </div>
        </div>
        <p className="mt-3 text-[15px] text-muted-foreground">
          {idea.existing_intersection_count == null
            ? 'How much joint work already exists is unknown, because the paper index did not answer.'
            : `${idea.existing_intersection_count.toLocaleString()} existing papers mention both fields.`}
        </p>
      </Block>

      {idea.rosetta_stone.length > 0 && (
        <Block title="Translation between the fields">
          <ul className="space-y-3">
            {idea.rosetta_stone.map((row, i) => (
              <li key={i} className="overflow-hidden rounded-2xl border">
                <div className="grid grid-cols-2 font-semibold">
                  <span className="break-words bg-other-soft px-4 py-3">{row.concept_b}</span>
                  <span className="break-words bg-own-soft px-4 py-3">{row.concept_a}</span>
                </div>
                <div className="space-y-1 px-4 py-3 text-[15px]">
                  {row.analogy_mapping && <p>{row.analogy_mapping}</p>}
                  {row.where_it_breaks && <p className="text-muted-foreground">Where it breaks: {row.where_it_breaks}</p>}
                </div>
              </li>
            ))}
          </ul>
        </Block>
      )}

      {verdict && (
        <Block title={`The skeptic says: ${plainVerdict(verdict.verdict).toLowerCase()}`}>
          <div className="grid gap-8 md:grid-cols-[1fr_16rem]">
            <ul className="list-disc space-y-2 pl-5 text-[15px] marker:text-ember">
              {verdict.critiques.map((c, i) => <li key={i}>{c}</li>)}
            </ul>
            <dl className="space-y-3">
              {AXES.filter(([key]) => idea.rating_breakdown[key] != null).map(([key, name]) => {
                const pct = Math.round(idea.rating_breakdown[key] * 100)
                return (
                  <div key={key}>
                    <div className="flex justify-between text-[15px]">
                      <dt>{name}</dt>
                      <dd className="font-semibold tabular-nums">{pct}</dd>
                    </div>
                    <div className="mt-1 h-2 rounded-full bg-muted">
                      <div className="h-full rounded-full bg-gradient-to-r from-input to-own" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                )
              })}
            </dl>
          </div>
        </Block>
      )}

      {idea.shared_citations.length > 0 && (
        <Block title="Work both fields cite">
          <ul className="space-y-2 text-[15px]">
            {idea.shared_citations.map((c) => (
              <li key={c.work_id}><OutLink href={c.url}>{c.title}</OutLink> {c.year}</li>
            ))}
          </ul>
        </Block>
      )}

      {idea.intersection_trend.length > 1 && (
        <Block title="Is anyone doing this already?">
          <TrendSparkline points={idea.intersection_trend} />
        </Block>
      )}
    </article>
  )
}
