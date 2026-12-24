import { useState, useEffect } from 'react'
import { Loader2 } from 'lucide-react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { startWorkflow } from '@/lib/api'
import { Empty, Notice, Page } from '@/components/ui/kit'
import { useWorkflow } from '@/hooks/useWorkflow'
import { WorkflowCanvas } from '@/components/workflow/WorkflowCanvas'
import { CopilotPanel } from '@/components/workflow/CopilotPanel'
import { SummaryPanel } from '@/components/workflow/SummaryPanel'
import { useSessionStore } from '@/store/useSessionStore'

export function Workflow() {
  const [searchParams] = useSearchParams()
  const isDemo = searchParams.get('demo') === 'true'
  const navigate = useNavigate()
  const { syncRunNodes, hydrateFromRun } = useSessionStore()

  const [query, setQuery] = useState(isDemo ? 'neurology + machine learning' : '')
  const [runId, setRunId] = useState<string | null>(null)
  const [isStarting, setIsStarting] = useState(false)
  const [startError, setStartError] = useState<string | null>(null)
  
  const { data: statusData, error } = useWorkflow(runId)
  const run = statusData?.run

  useEffect(() => {
    if (run?.nodes) {
      syncRunNodes(run.nodes)
    }
  }, [run?.nodes, syncRunNodes])

  // Auto-start demo mode
  useEffect(() => {
    if (isDemo && !runId && !isStarting && !startError && query) {
      const timer = setTimeout(() => {
        executeRun(query)
      }, 500)
      return () => clearTimeout(timer)
    }
  }, [isDemo, runId, isStarting, startError, query])

  // When finished, load the results into the other pages; a demo then opens its report
  useEffect(() => {
    if (run?.status === 'completed') {
      if (runId) {
        hydrateFromRun(runId)
      }
      
      if (isDemo) {
        // Wait 3 seconds then auto navigate
        const timer = setTimeout(() => {
          navigate(`/workspace?run_id=${runId}`)
        }, 3000)
        return () => clearTimeout(timer)
      }
    }
  }, [run?.status, isDemo, navigate, runId, hydrateFromRun])

  const executeRun = async (q: string) => {
    if (!q.trim()) return
    
    setIsStarting(true)
    setStartError(null)
    setRunId(null)
    
    try {
      const res = await startWorkflow(q.trim())
      setRunId(res.run_id)
    } catch (err) {
      console.error(err)
      setStartError(err instanceof Error ? err.message : 'Could not start the workflow.')
    } finally {
      setIsStarting(false)
    }
  }

  const handleRun = (e: React.FormEvent) => {
    e.preventDefault()
    executeRun(query)
  }

  const running = isStarting || run?.status === 'running'

  return (
    <Page title="Research copilot" intro="Reads the papers on one topic in full and writes a report: summary, gaps, contradictions and references.">
      <form onSubmit={handleRun} className="mb-8 flex max-w-2xl flex-col gap-3 sm:flex-row">
        <label htmlFor="workflow-topic" className="sr-only">Topic for the report</label>
        <input id="workflow-topic" className="field" placeholder="Topic, or two joined with +" value={query} onChange={(e) => setQuery(e.target.value)} disabled={running} />
        <button className="btn btn-primary" disabled={!query.trim() || running}>
          {running && <Loader2 className="size-4 animate-spin" />}
          {running ? 'Writing' : 'Write a report'}
        </button>
      </form>

      <div className="space-y-6">
        {startError && <Notice tone="error">The report could not be started: {startError}</Notice>}
        {error && <Notice tone="error">Lost contact with the running report: {error.message}</Notice>}
        {run?.status === 'completed' && run.summary && runId && <SummaryPanel runId={runId} summary={run.summary} />}
        {runId ? (
          <div className="grid gap-6 lg:h-[70vh] lg:grid-cols-[minmax(0,1fr)_22rem]">
            <div className="flex h-[60vh] overflow-hidden rounded-3xl border lg:h-auto"><WorkflowCanvas nodesState={run?.nodes || []} /></div>
            <CopilotPanel logs={run?.logs || []} />
          </div>
        ) : (
          !startError && <Empty title="Nothing running yet">Enter a topic above. You can watch each step as it happens.</Empty>
        )}
      </div>
    </Page>
  )
}
