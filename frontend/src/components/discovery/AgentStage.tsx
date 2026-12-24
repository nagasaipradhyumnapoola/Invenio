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
  /** The server steps this agent owns, with a plain heading for each. */
  steps: Record<string, string>
}

/** The five agents, in the order they work. */
export const AGENTS: Agent[] = [
  {
    id: 'problem', name: 'Problem', job: 'Finds what your topic is stuck on',
    steps: { analyze_seed: 'Reading your topic', frame_problem: 'What it is stuck on' },
  },
  {
    id: 'scout', name: 'Scouts', job: 'Search other fields that already solve it',
    steps: { plan_search: 'Who might already know', guided_search: 'Reading their papers', score_and_prune: 'Who is worth keeping' },
  },
  { id: 'translator', name: 'Translator', job: 'Maps their concepts onto yours', steps: { translate: 'What matches what' } },
  { id: 'predictor', name: 'Predictor', job: 'Proposes the new field and a first experiment', steps: { predict: 'What could grow from it' } },
  { id: 'skeptic', name: 'Skeptic', job: 'Throws out what the evidence cannot carry', steps: { skeptic: 'Trying to break each idea' } },
]

/** The agents introduced one per line, in working order. */
export function AgentRow() {
  return (
    <ol className="border-b">
      {AGENTS.map((agent) => (
        <li key={agent.id} className="grid gap-x-8 gap-y-1 border-t py-5 md:grid-cols-[16rem_1fr] md:items-baseline">
          <h3 className="text-2xl sm:text-3xl">{agent.name}</h3>
          <p className="text-lg text-muted-foreground">{agent.job}</p>
        </li>
      ))}
    </ol>
  )
}
