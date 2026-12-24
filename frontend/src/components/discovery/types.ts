export interface DiscoveryPaper {
  id: string
  title: string
  abstract?: string
  year?: number | null
  url: string
  journal?: string | null
}

export interface Prediction {
  new_field: string
  prediction: string
  first_experiment: string
  falsifier: string
  basis: 'llm' | 'rules'
  paper_ids: string[]
}

export interface Idea {
  id: string
  target_domain: string
  lens_label: string
  emergent_topic_name: string
  problem_solved: string
  known_solution: string
  why_it_connects: string
  prediction: Prediction | null
  search_query_used: string
  opportunity_score: number
  rating_breakdown: Record<string, number>
  existing_intersection_count: number | null
  maturity_stage: string
  rosetta_stone: Array<{ mechanism: string; concept_a: string; concept_b: string; analogy_mapping: string; where_it_breaks: string }>
  skeptic_verdict: { verdict: string; critiques: string[]; strengths: string[]; required_validations: string[]; llm_powered: boolean } | null
  shared_citations: Array<{ work_id: string; title: string; year?: number; url?: string }>
  intersection_trend: Array<{ year: number; count: number }>
  target_papers: DiscoveryPaper[]
  seed_paper_title: string
  seed_paper_url: string
  seed_excerpt: string
}

export interface Discovery {
  seed_topic: string
  max_year: number | null
  seed_papers: DiscoveryPaper[]
  problem_frame: { needs: Array<{ statement: string; function: string }>; basis: 'llm' | 'rules' } | null
  agent_basis: Record<string, 'llm' | 'rules'>
  source_warnings: string[]
  possibilities: Idea[]
  rejected_candidates: Array<{ domain: string; reason: string }>
  execution_chain: import('./AgentStage').ChainStep[]
}

const VERDICTS: Record<string, string> = {
  'Strong Isomorphism': 'Strong match',
  'Promising — Needs Test': 'Worth testing',
  'Weak Metaphor': 'Weak so far',
}

export const plainVerdict = (verdict?: string) => (verdict && VERDICTS[verdict]) || 'Not reviewed'

export const capitalise = (text: string) => text.charAt(0).toUpperCase() + text.slice(1)
