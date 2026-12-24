import { useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Download, Loader2 } from 'lucide-react'
import { Empty, Notice, Page } from '@/components/ui/kit'
import { useWorkspace, useGenerateWorkspace, useExportWorkspace } from '@/hooks/useWorkspace'
import { DocumentEditor } from '@/components/workspace/DocumentEditor'
import { ExportModal } from '@/components/workspace/ExportModal'
import { useState } from 'react'

import { useSessionStore } from '../store/useSessionStore'

export function Workspace() {
  const [searchParams] = useSearchParams()
  const activeSessionId = useSessionStore(state => state.activeSessionId)
  const runId = searchParams.get('run_id') || activeSessionId
  
  const [workspaceId, setWorkspaceId] = useState<string | null>(null)
  const [showExport, setShowExport] = useState(false)

  const { mutateAsync: generate, isPending: isGenerating, error: generateError } = useGenerateWorkspace()
  const { data, error: loadError } = useWorkspace(workspaceId)
  const { mutateAsync: exportReport } = useExportWorkspace()

  const error = generateError || loadError
  const packages = useSessionStore(state => state.packages)
  const isStatelessSession = Boolean(runId && /^(cd|radar)-/.test(runId))

  // Auto-generate workspace if we arrive with a workflow run_id (not a stateless cross-domain session)
  useEffect(() => {
    if (runId && !isStatelessSession && !workspaceId && !isGenerating && !generateError) {
      generate(runId).then((res) => setWorkspaceId(res.workspace_id)).catch(console.error)
    }
  }, [runId, isStatelessSession, workspaceId, isGenerating, generateError, generate])

  const handleExport = async (format: 'markdown' | 'html' | 'bibtex') => {
    if (!workspaceId) return
    const res = await exportReport({ workspaceId, format })
    
    // Create downloadable blob
    const blob = new Blob([res.content], { type: 'text/plain' })
    const url = window.URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `report_${workspaceId}.${format === 'markdown' ? 'md' : format}`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    window.URL.revokeObjectURL(url)
  }

  const workspace = data?.workspace || (isStatelessSession && packages?.crossDomainPackage ? {
    id: runId || 'session',
    query: packages.crossDomainPackage.query || `${packages.crossDomainPackage.domain_a} × ${packages.crossDomainPackage.domain_b}`,
    sections: [
      {
        id: 'summary',
        title: 'Ideas',
        type: 'summary' as const,
        content: packages.reportPackage?.markdown_content || '',
        insights: (packages.crossDomainPackage.opportunities || []).map((o: any) => ({
          id: o.id,
          type: 'opportunity' as const,
          title: o.title,
          description: o.hypothesis,
          confidence: o.opportunity_score ?? o.confidence ?? 0.5,
          related_paper_ids: [...(o.supporting_papers_a || []), ...(o.supporting_papers_b || [])],
          reasoning: o.research_question || o.reasoning || '',
        })),
      },
    ],
  } : null)

  if (!runId) {
    return (
      <Page title="Report">
        <Empty title="No report yet" action={<Link to="/workflow" className="btn btn-primary">Write a report</Link>}>
          Explore a topic or run the research copilot, and the report opens here.
        </Empty>
      </Page>
    )
  }

  if (error) return <Page title="Report"><Notice tone="error">The report could not be opened: {error.message}</Notice></Page>

  if (!workspace) {
    return (
      <Page title="Report">
        <p className="flex items-center gap-3 text-lg" role="status"><Loader2 className="size-5 animate-spin" /> Putting the report together</p>
      </Page>
    )
  }

  return (
    <Page
      title="Report"
      intro={workspace.query}
      actions={workspaceId && <button type="button" onClick={() => setShowExport(true)} className="btn btn-plain"><Download className="size-4" /> Download</button>}
    >
      <DocumentEditor key={workspace.id} sections={workspace.sections} />
      {showExport && <ExportModal onExport={handleExport} onClose={() => setShowExport(false)} />}
    </Page>
  )
}
