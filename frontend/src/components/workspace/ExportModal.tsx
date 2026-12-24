import { useState } from 'react'
import * as Dialog from '@radix-ui/react-dialog'
import { Loader2, X } from 'lucide-react'
import { Notice } from '@/components/ui/kit'

type Format = 'markdown' | 'html' | 'bibtex'

const FORMATS: Array<{ id: Format; label: string; use: string }> = [
  { id: 'markdown', label: 'Markdown', use: 'For notes, Notion or GitHub' },
  { id: 'html', label: 'Web page', use: 'Opens in any browser' },
  { id: 'bibtex', label: 'References', use: 'BibTeX, for LaTeX and citation managers' },
]

interface ExportModalProps {
  onExport: (format: Format) => Promise<void>
  onClose: () => void
}

export function ExportModal({ onExport, onClose }: ExportModalProps) {
  const [busy, setBusy] = useState<Format | null>(null)
  const [error, setError] = useState<string | null>(null)

  const run = async (format: Format) => {
    setBusy(format)
    setError(null)
    try {
      await onExport(format)
      onClose()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'The file could not be created.')
      setBusy(null)
    }
  }

  return (
    <Dialog.Root open onOpenChange={(open) => !open && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-40 bg-black/70" />
        <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[26rem] max-w-[92vw] -translate-x-1/2 -translate-y-1/2 ember-edge rounded-3xl bg-card p-6" aria-describedby={undefined}>
          <div className="flex items-center justify-between">
            <Dialog.Title className="text-2xl">Download the report</Dialog.Title>
            <Dialog.Close className="grid size-11 place-items-center rounded-full hover:bg-muted" aria-label="Close"><X className="size-5" /></Dialog.Close>
          </div>
          <ul className="mt-4">
            {FORMATS.map((f) => (
              <li key={f.id}>
                <button type="button" disabled={busy !== null} onClick={() => run(f.id)} className="flex w-full items-center justify-between border-t py-4 text-left hover:bg-secondary disabled:opacity-60">
                  <span><span className="block font-semibold">{f.label}</span><span className="text-[15px] text-muted-foreground">{f.use}</span></span>
                  {busy === f.id && <Loader2 className="size-5 animate-spin" />}
                </button>
              </li>
            ))}
          </ul>
          {error && <Notice tone="error">{error}</Notice>}
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  )
}
