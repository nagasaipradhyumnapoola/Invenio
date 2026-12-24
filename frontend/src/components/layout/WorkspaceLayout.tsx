import { useEffect } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { X } from 'lucide-react'
import { Outlet, useLocation, useNavigate } from 'react-router-dom'
import { OutLink } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'
import { BottomDock, TopBar } from './Navigation'

const HIDDEN_KEYS = new Set(['id', 'type', 'title', 'label', 'url', 'pdf_url', 'provider_id', 'rank_score', 'domain_side'])

/** Details of whatever was last clicked on a papers, map or evidence page. */
function Inspector() {
  const { activeInspectorNode: node, setInspectorNode, loadSession } = useSessionStore()
  const navigate = useNavigate()
  const name = String(node?.title || node?.label || node?.description || node?.id || '')
  const close = () => setInspectorNode(null)
  return (
    <Dialog.Root open={Boolean(node)} onOpenChange={(open) => !open && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/70" />
        <Dialog.Content className="fixed inset-y-0 right-0 z-50 flex w-[26rem] max-w-[92vw] flex-col gap-5 overflow-y-auto bg-background p-6" aria-describedby={undefined}>
          <div className="flex items-start justify-between gap-4">
            <Dialog.Title className="min-w-0 break-words text-2xl">{name}</Dialog.Title>
            <Dialog.Close className="grid size-11 shrink-0 place-items-center rounded-full hover:bg-muted" aria-label="Close"><X className="size-5" /></Dialog.Close>
          </div>
          {node?.url && <OutLink href={node.url}>Open the source</OutLink>}
          <dl className="space-y-4">
            {Object.entries(node || {}).map(([key, value]) =>
              HIDDEN_KEYS.has(key) || value === null || value === '' || typeof value === 'object' ? null : (
                <div key={key}>
                  <dt className="text-sm text-muted-foreground">{(key.charAt(0).toUpperCase() + key.slice(1)).replace(/_/g, ' ')}</dt>
                  <dd className="break-words">{String(value)}</dd>
                </div>
              )
            )}
          </dl>
          {node?.type !== 'Paper' && node?.label && (
            <button type="button" className="btn btn-primary" onClick={() => { close(); navigate('/dashboard'); loadSession(name) }}>
              Explore this as a topic
            </button>
          )}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}

export function WorkspaceLayout() {
  const { pathname } = useLocation()
  useEffect(() => {
    // Braces matter: scrollTo returns a promise in newer browsers, and React would call it as a clean-up
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="min-h-screen">
      <TopBar />
      <main id="main-content" className="min-w-0 overflow-x-clip px-5 pb-28 pt-4 sm:px-8"><Outlet /></main>
      <BottomDock />
      <Inspector />
    </div>
  )
}
