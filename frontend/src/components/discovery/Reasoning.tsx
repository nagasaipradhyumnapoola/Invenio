import { useState } from 'react'
import { ArrowRight, Check, Loader2 } from 'lucide-react'
import { motion } from 'motion/react'
import { AnimatedShinyText } from '@/components/ui/animated-shiny-text'
import { BorderBeam } from '@/components/ui/border-beam'
import { EclipseMark, OutLink } from '@/components/ui/kit'
import { cn } from '@/lib/utils'
import { AGENTS, type Agent, type ChainStep, type Thought } from './AgentStage'

export type View = 'result' | (string & {})

const KINDS: Record<Thought['kind'], { label: string; dot: string }> = {
  looked: { label: 'Looked', dot: 'bg-muted-foreground/60' },
  noticed: { label: 'Noticed', dot: 'bg-own' },
  decided: { label: 'Decided', dot: 'bg-ember shadow-[0_0_12px_hsl(var(--ember)/0.8)]' },
  ruled_out: { label: 'Ruled out', dot: 'border-2 border-ember-red bg-background' },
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

/** The run itself is the menu: pick an agent to read its reasoning, or the eclipse for the result. */
export function AgentStrip({ steps, view, ready, onPick }: { steps: ChainStep[]; view: View; ready: boolean; onPick: (view: View) => void }) {
  const items = [
    ...AGENTS.map((agent) => ({ id: agent.id, name: agent.name, line: conclusion(agent, steps), state: stateOf(agent, steps), icon: agent.icon })),
    { id: 'result', name: 'Result', line: ready ? 'What could grow here' : 'Comes last', state: ready ? ('done' as const) : ('waiting' as const), icon: null },
  ]
  return (
    <nav aria-label="Agents in this run" className="isolate">
      <ol className="-mx-3 grid grid-cols-6 sm:mx-0">
        {items.map((item, i) => {
          const on = view === item.id
          const Icon = item.icon
          return (
            <li key={item.id} className="min-w-0 [position:relative]">
              {i > 0 && (
                <span
                  aria-hidden="true"
                  className={cn('absolute right-1/2 top-[1.875rem] -z-10 h-px w-full transition-colors duration-700 sm:top-10', item.state === 'waiting' ? 'bg-border' : 'bg-gradient-to-r from-ember-red/60 to-ember/60')}
                />
              )}
              <button
                type="button"
                disabled={item.state === 'waiting'}
                aria-current={on ? 'step' : undefined}
                onClick={() => onPick(item.id)}
                className="group relative flex w-full flex-col items-center gap-2 rounded-2xl py-2 text-center sm:px-1 disabled:cursor-default"
              >
                <span
                  className={cn(
                    'relative grid size-11 place-items-center rounded-full border transition-all duration-500 sm:size-16',
                    item.state === 'waiting' ? 'border-border bg-background text-muted-foreground' : 'border-transparent bg-other text-foreground group-hover:border-ember/50',
                    on && '!border-ember/80 shadow-[0_0_34px_hsl(var(--ember-red)/0.45)]'
                  )}
                >
                  {item.state === 'working' ? <Loader2 className="size-5 animate-spin sm:size-6" /> : Icon ? <Icon className="size-5 sm:size-6" strokeWidth={1.75} /> : <EclipseMark className={cn('h-5 sm:h-7', item.state === 'waiting' && 'opacity-40')} />}
                  {item.state === 'done' && Icon && (
                    <span className="absolute -right-1 -top-1 hidden size-5 place-items-center rounded-full border border-ember/60 bg-background text-ember sm:grid">
                      <Check className="size-3" strokeWidth={3} aria-label="finished" />
                    </span>
                  )}
                </span>
                <span className="w-full">
                  <span className={cn('block text-[13px] font-medium tracking-tight sm:font-display sm:text-lg', !on && 'text-muted-foreground group-hover:text-foreground')}>{item.name}</span>
                  <span className="mx-auto hidden max-w-[13rem] text-sm leading-snug text-muted-foreground md:line-clamp-2">{item.line}</span>
                </span>
              </button>
            </li>
          )
        })}
      </ol>
    </nav>
  )
}

function ThoughtRow({ thought, order }: { thought: Thought; order: number }) {
  const kind = KINDS[thought.kind]
  return (
    <motion.li
      layout="position"
      initial={{ opacity: 0, y: 10, filter: 'blur(4px)' }}
      animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
      transition={{ duration: 0.4, delay: Math.min(order, 8) * 0.05 }}
      className="relative grid gap-x-8 gap-y-2 pb-7 pl-8 last:pb-0 lg:grid-cols-[minmax(0,1fr)_20rem]"
    >
      <span aria-hidden="true" className={cn('absolute left-[3px] top-[7px] size-3 rounded-full', kind.dot)} />
      <div className="min-w-0">
        <p className="text-sm text-muted-foreground">{kind.label}</p>
        <p className={cn('mt-0.5 text-lg leading-snug [overflow-wrap:anywhere]', thought.kind === 'ruled_out' && 'text-muted-foreground')}>{thought.text}</p>
        {thought.because && <p className="mt-1.5 max-w-[70ch] leading-relaxed text-muted-foreground [overflow-wrap:anywhere]">{thought.because}</p>}
      </div>
      {!!thought.papers?.length && (
        <ul className="min-w-0 space-y-2 text-[15px] leading-snug lg:pt-6">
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
        <ol className="relative mt-5 before:absolute before:bottom-3 before:left-2 before:top-3 before:w-px before:bg-border">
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
    <section className="relative overflow-hidden rounded-3xl border bg-card p-5 sm:p-9" aria-busy={working}>
      {working && <BorderBeam size={180} duration={7} borderWidth={1.5} colorFrom="#e0925c" colorTo="#b9483a" />}
      <header className="flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1">
        <h2 className="text-3xl">{agent.name === 'Scouts' ? 'How the scouts reasoned' : `How the ${agent.name.toLowerCase()} agent reasoned`}</h2>
        <p className="text-[15px] text-muted-foreground">
          {working ? 'Working now' : [basis && (basis === 'llm' ? 'Used AI' : 'Followed fixed rules, no AI'), seconds >= 1 && `took ${Math.round(seconds)} seconds`].filter(Boolean).join(', ')}
        </p>
      </header>
      <div className="mt-8 space-y-10">
        {mine.map((s) => <StepReasoning key={s.step_id} step={s} heading={agent.steps[s.step_id]} />)}
        {!mine.length && <p className="text-muted-foreground">Starting</p>}
      </div>
      {canGoOn && !working && (
        <button type="button" className="btn btn-plain mt-9" onClick={() => onPick(next?.id ?? 'result')}>
          {next ? `Next, the ${next.name.toLowerCase()}` : 'See the result'} <ArrowRight className="size-4" />
        </button>
      )}
    </section>
  )
}
