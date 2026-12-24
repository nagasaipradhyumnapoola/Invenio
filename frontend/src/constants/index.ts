/**
 * Invenio — Application Constants
 *
 * Central location for all static configuration values.
 * These are compile-time constants — not runtime config.
 *
 * Runtime config (API URLs, feature flags) lives in:
 * - src/config/env.ts (derived from import.meta.env)
 * - shared/config/index.ts (cross-workspace defaults)
 */

/* ─── App Identity ─────────────────────────────── */
export const APP_NAME = 'Invenio' as const
export const APP_TAGLINE = 'AI Research Operating System' as const
export const APP_VERSION = '0.1.0' as const

/* ─── Navigation ───────────────────────────────── */
export const NAV_GROUPS = [
  {
    title: 'Start',
    items: [
      { label: 'Discover', path: '/dashboard', icon: 'Sparkles' },
      { label: 'The 1955 test', path: '/time-test', icon: 'History' },
    ],
  },
  {
    title: 'This topic',
    items: [
      { label: 'Ideas', path: '/hypotheses', icon: 'Lightbulb' },
      { label: 'Papers', path: '/research', icon: 'BookOpen' },
      { label: 'Map', path: '/knowledge-graph', icon: 'Map' },
      { label: 'Evidence', path: '/evidence', icon: 'Quote' },
      { label: 'Disagreements', path: '/contradictions', icon: 'Scale' },
      { label: 'People', path: '/authors', icon: 'Users' },
      { label: 'Datasets', path: '/datasets', icon: 'Database' },
      { label: 'Code', path: '/repositories', icon: 'GitBranch' },
    ],
  },
  {
    title: 'Write',
    items: [
      { label: 'Research copilot', path: '/workflow', icon: 'Workflow' },
      { label: 'Report', path: '/workspace', icon: 'FileText' },
    ],
  },
  { title: 'You', items: [{ label: 'Settings', path: '/settings', icon: 'Settings' }] },
] as const

/** Pages with a place in the dock; the rest are under More. */
export const DOCK_PATHS: readonly string[] = ['/dashboard', '/hypotheses', '/research', '/knowledge-graph', '/evidence', '/workspace']

/* ─── Pagination ───────────────────────────────── */
export const DEFAULT_PAGE_SIZE = 20
export const PAGE_SIZE_OPTIONS = [10, 20, 50, 100] as const

/* ─── Module Status ────────────────────────────── */
/**
 * Module readiness states.
 * Phase 1: All modules are PLANNED.
 * Future phases will promote modules to BETA → STABLE.
 */
export const MODULE_STATUS = {
  PLANNED: 'planned',
  IN_DEVELOPMENT: 'in_development',
  BETA: 'beta',
  STABLE: 'stable',
} as const

export type ModuleStatus = (typeof MODULE_STATUS)[keyof typeof MODULE_STATUS]

/* ─── Nitro Agent Modules ──────────────────────── */
export const NITRO_MODULES = [
  { id: 'planner', label: 'Planner', status: MODULE_STATUS.PLANNED },
  { id: 'research', label: 'Research', status: MODULE_STATUS.PLANNED },
  { id: 'datasets', label: 'Datasets', status: MODULE_STATUS.PLANNED },
  { id: 'repositories', label: 'Repositories', status: MODULE_STATUS.PLANNED },
  { id: 'knowledge_graph', label: 'Knowledge Graph', status: MODULE_STATUS.PLANNED },
  { id: 'evidence', label: 'Evidence', status: MODULE_STATUS.PLANNED },
  { id: 'correlation', label: 'Correlation', status: MODULE_STATUS.PLANNED },
  { id: 'hypothesis', label: 'Hypothesis', status: MODULE_STATUS.PLANNED },
  { id: 'reports', label: 'Reports', status: MODULE_STATUS.PLANNED },
] as const

/* ─── API ──────────────────────────────────────── */
/** Future: Move to env.ts — defined here for Phase 1 reference */
export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.PROD ? '' : 'http://localhost:8000')
export const API_VERSION = 'v1'
export const API_PREFIX = `/api/${API_VERSION}`
