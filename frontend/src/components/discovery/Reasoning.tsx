import { useState } from 'react'
import { motion } from 'motion/react'
import { AnimatedShinyText } from '@/components/ui/animated-shiny-text'
import { OutLink } from '@/components/ui/kit'
import { cn } from '@/lib/utils'
import { AGENTS, type Agent, type ChainStep, type Thought } from './AgentStage'

export type View = 'result' | (string & {})

const KINDS: Record<Thought['kind'], { label: string; tone: string }> = {
  looked: { label: 'Looked', tone: 'text-muted-foreground' },
  noticed: { label: 'Noticed', tone: 'text-muted-foreground' },
  decided: { label: 'Decided', tone: 'text-ember' },
  ruled_out: { label: 'Ruled out', tone: 'text-muted-foreground line-through decoration-ember-red' },
}
const FIRST_SHOWN = 6

const stepsOf = (agent: Agent, steps: ChainStep[]) => steps.filter((s) => s.step_id in agent.steps)

// Topics saved before agents explained themselves only have plain lines
const thoughtsOf = (step?: ChainStep): Thought[] =>
  step?.thoughts?.length ? step.thoughts : (step?.details || []).map((text) => ({ kind: 'noticed', text }))

function stateOf(agent: Agent, steps: ChainStep[]): 'waiting' | 'working' | 'done' {
  const mine = stepsOf(agent, steps)
  if (!mine.length) return 'waiting'
  return mine.length === Object.keys(agent.steps).length && mine.every((s) => s.status !== 'running') ? 'done' : 'working'
}

/** The agent to show while nobody has picked one: whoever is working, or worked last. */
export function currentAgent(steps: ChainStep[]): string {
  return AGENTS.filter((a) => stepsOf(a, steps).length).at(-1)?.id ?? AGENTS[0].id
}

/** One line on where an agent has got to, for the strip. */
function conclusion(agent: Agent, steps: ChainStep[]): string {
  const latest = stepsOf(agent, steps).at(-1)
  if (!latest) return agent.job
  if (latest.status === 'running') return latest.summary || 'Thinking'
  const thoughts = thoughtsOf(latest)
  const decided = thoughts.filter((t) => t.kind === 'decided')
  const dropped = thoughts.filter((t) => t.kind === 'ruled_out').length
  if (agent.id === 'problem') return decided[0]?.text || 'Reading your topic'
  if (latest.step_id === 'score_and_prune') return `Kept ${decided.length} of ${decided.length + dropped} fields`
  if (agent.id === 'translator') {
    const matches = thoughts.filter((t) => t.because).length
    return `${matches} ${matches === 1 ? 'idea' : 'ideas'} matched`
  }
  if (agent.id === 'predictor') return `${decided.length} new ${decided.length === 1 ? 'field' : 'fields'}`
  if (agent.id === 'skeptic') return dropped ? `Threw out ${dropped}, left ${decided.length}` : `Questioned ${decided.length}, threw out none`
  return latest.summary || agent.job
}

/** The run itself is the menu: pick an agent to read its reasoning, or the result. */
export function AgentStrip({ steps, view, ready, onPick }: { steps: ChainStep[]; view: View; ready: boolean; onPick: (view: View) => void }) {
  const items = [
    ...AGENTS.map((agent) => ({ id: agent.id, name: agent.name, line: conclusion(agent, steps), state: stateOf(agent, steps) })),
    { id: 'result', name: 'Result', line: ready ? 'What could grow here' : 'Comes last', state: ready ? ('done' as const) : ('waiting' as const) },
  ]
  return (
    <nav aria-label="Agents in this run">
      <ol className="grid grid-cols-3 gap-x-4 gap-y-3 md:grid-cols-6 md:gap-x-6">
        {items.map((item) => {
          const on = view === item.id
          return (
            <li key={item.id} className="min-w-0">
              <button
                type="button"
                disabled={item.state === 'waiting'}
                aria-current={on ? 'step' : undefined}
                onClick={() => onPick(item.id)}
                className={cn(
                  'group flex h-full min-h-14 w-full flex-col items-start border-t-2 pt-3 text-left transition-colors disabled:cursor-default',
                  item.state === 'waiting' ? 'border-border text-muted-foreground' : on ? 'border-foreground' : 'border-input/60 hover:border-foreground',
                  item.state === 'working' && 'border-ember'
                )}
              >
                <span className={cn('font-display text-lg font-medium md:text-xl', !on && 'text-muted-foreground group-hover:group-enabled:text-foreground')}>{item.name}</span>
                <span className="mt-1 hidden text-[15px] leading-snug text-muted-foreground md:line-clamp-3">{item.line}</span>
                {item.state === 'working' && <span className="sr-only">Working now</span>}
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

/** One line of the ledger: what kind of thought, the thought and its reason, the papers. */
function ThoughtRow({ thought, order }: { thought: Thought; order: number }) {
  const kind = KINDS[thought.kind]
  return (
    <motion.li
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      transition={{ duration: 0.3, delay: Math.min(order, 8) * 0.04 }}
      className="grid gap-x-8 gap-y-1.5 border-t py-5 md:grid-cols-[7rem_minmax(0,1fr)] lg:grid-cols-[7rem_minmax(0,1fr)_22rem]"
    >
      <p className={cn('text-[15px] leading-7', kind.tone)}>{kind.label}</p>
      <div className="min-w-0">
        <p className={cn('text-lg leading-7 [overflow-wrap:anywhere]', thought.kind === 'ruled_out' && 'text-muted-foreground')}>{thought.text}</p>
        {thought.because && <p className="mt-1 max-w-[65ch] leading-relaxed text-muted-foreground [overflow-wrap:anywhere]">{thought.because}</p>}
      </div>
      {!!thought.papers?.length && (
        <ul className="min-w-0 space-y-2 pt-1 text-[15px] leading-snug md:col-start-2 lg:col-start-3">
          {thought.papers.map((p, i) => (
            <li key={i}><OutLink href={p.url}>{p.title}</OutLink> <span className="text-muted-foreground">{p.year ?? 'year unknown'}</span></li>
          ))}
        </ul>
      )}
    </motion.li>
  )
}

function StepReasoning({ step, heading }: { step: ChainStep; heading: string }) {
  const [all, setAll] = useState(false)
  const running = step.status === 'running'
  const thoughts = thoughtsOf(step)
  // While results stream in, the newest finding goes on top where it can be seen
  const ordered = running ? [...thoughts].reverse() : thoughts
  const shown = all ? ordered : ordered.slice(0, FIRST_SHOWN)
  return (
    <section>
      <h3 className="text-xl">
        {running ? <AnimatedShinyText shimmerWidth={140} className="mx-0 max-w-none text-foreground/70 dark:text-foreground/70">{heading}</AnimatedShinyText> : heading}
        {running && step.summary && <span className="block font-sans text-[15px] font-normal text-muted-foreground">{step.summary}</span>}
      </h3>
      {shown.length > 0 && (
        <ol className="mt-4 border-b">
          {shown.map((t, i) => <ThoughtRow key={t.kind + t.text} thought={t} order={i} />)}
        </ol>
      )}
      {ordered.length > FIRST_SHOWN && (
        <button type="button" className="btn btn-plain mt-6" onClick={() => setAll(!all)} aria-expanded={all}>
          {all ? 'Show fewer' : `Show all ${ordered.length}`}
        </button>
      )}
    </section>
  )
}

/** Everything one agent looked at, noticed, decided and ruled out, with its reasons. */
export function AgentReasoning({ agentId, steps, ready, onPick }: { agentId: string; steps: ChainStep[]; ready: boolean; onPick: (view: View) => void }) {
  const index = AGENTS.findIndex((a) => a.id === agentId)
  const agent = AGENTS[index]
  const working = stateOf(agent, steps) !== 'done'
  // The step under way goes on top, so its findings appear in view
  const mine = working ? stepsOf(agent, steps).reverse() : stepsOf(agent, steps)
  const basis = mine.at(-1)?.basis
  const seconds = mine.reduce((sum, s) => sum + (s.duration_ms || 0), 0) / 1000
  const next = AGENTS[index + 1]
  const canGoOn = next ? stepsOf(next, steps).length > 0 : ready
  return (
    <section aria-busy={working}>
      <header className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="text-3xl">{agent.name === 'Scouts' ? 'How the scouts reasoned' : `How the ${agent.name.toLowerCase()} agent reasoned`}</h2>
        <p className="text-[15px] text-muted-foreground">
          {working ? 'Working now' : [basis && (basis === 'llm' ? 'Used AI' : 'Followed fixed rules, no AI'), seconds >= 1 && `took ${Math.round(seconds)} seconds`].filter(Boolean).join(', ')}
        </p>
      </header>
      <div className="mt-8 space-y-12">
        {mine.map((s) => <StepReasoning key={s.step_id} step={s} heading={agent.steps[s.step_id]} />)}
        {!mine.length && <p className="text-muted-foreground">Starting</p>}
      </div>
      {canGoOn && !working && (
        <button type="button" className="btn btn-plain mt-9" onClick={() => onPick(next?.id ?? 'result')}>
          {next ? `Next, the ${next.name.toLowerCase()}` : 'See the result'}
        </button>
      )}
    </section>
  )
}
