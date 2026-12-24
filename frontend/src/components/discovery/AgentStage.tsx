import { Fragment, useRef, type RefObject } from 'react'
import { FlaskConical, Languages, Puzzle, ShieldAlert, Telescope, type LucideIcon } from 'lucide-react'
import { AnimatedBeam } from '@/components/ui/animated-beam'

export interface Thought {
  kind: 'looked' | 'noticed' | 'decided' | 'ruled_out'
  text: string
  because?: string
  field?: string
  papers?: Array<{ title: string; url?: string; year?: number | null }>
}

export interface ChainStep {
  step_id: string
  title: string
  status: 'running' | 'done' | 'warning'
  summary?: string
  details?: string[]
  thoughts?: Thought[]
  basis?: 'llm' | 'rules' | null
  duration_ms?: number
}

export interface Agent {
  id: string
  name: string
  job: string
  icon: LucideIcon
  /** The server steps this agent owns, with a plain heading for each. */
  steps: Record<string, string>
}

/** The five agents, in the order they work. */
export const AGENTS: Agent[] = [
  {
    id: 'problem', name: 'Problem', job: 'Finds what your topic is stuck on', icon: Puzzle,
    steps: { analyze_seed: 'Reading your topic', frame_problem: 'What it is stuck on' },
  },
  {
    id: 'scout', name: 'Scouts', job: 'Search other fields that already solve it', icon: Telescope,
    steps: { plan_search: 'Who might already know', guided_search: 'Reading their papers', score_and_prune: 'Who is worth keeping' },
  },
  { id: 'translator', name: 'Translator', job: 'Maps their concepts onto yours', icon: Languages, steps: { translate: 'What matches what' } },
  { id: 'predictor', name: 'Predictor', job: 'Proposes the new field and a first experiment', icon: FlaskConical, steps: { predict: 'What could grow from it' } },
  { id: 'skeptic', name: 'Skeptic', job: 'Throws out what the evidence cannot carry', icon: ShieldAlert, steps: { skeptic: 'Trying to break each idea' } },
]

/** The agents introduced as a row of discs, with an idea travelling along the beams between them. */
export function AgentRow() {
  const container = useRef<HTMLOListElement>(null)
  const a = useRef<HTMLSpanElement>(null)
  const b = useRef<HTMLSpanElement>(null)
  const c = useRef<HTMLSpanElement>(null)
  const d = useRef<HTMLSpanElement>(null)
  const e = useRef<HTMLSpanElement>(null)
  const refs: RefObject<HTMLSpanElement | null>[] = [a, b, c, d, e]

  return (
    <ol ref={container} className="relative grid gap-5 md:grid-cols-5 md:gap-4">
      {AGENTS.map((agent, i) => {
        const Icon = agent.icon
        return (
          <Fragment key={agent.id}>
            <li className="flex items-start gap-4 md:flex-col md:items-center md:text-center">
              <span ref={refs[i]} className="relative z-10 grid size-16 shrink-0 place-items-center rounded-full bg-other md:size-20">
                <Icon className="size-7" strokeWidth={1.75} />
              </span>
              <div className="min-w-0">
                <h3 className="text-xl">{agent.name}</h3>
                <p className="mt-0.5 text-[15px] text-muted-foreground">{agent.job}</p>
              </div>
            </li>
            {i > 0 && (
              <AnimatedBeam
                className="hidden md:block"
                containerRef={container}
                fromRef={refs[i - 1]}
                toRef={refs[i]}
                duration={4}
                delay={(i - 1) * 0.8}
                pathColor="#ffffff"
                pathOpacity={0.14}
                pathWidth={2}
                gradientStartColor="#e0925c"
                gradientStopColor="#b9483a"
              />
            )}
          </Fragment>
        )
      })}
    </ol>
  )
}
