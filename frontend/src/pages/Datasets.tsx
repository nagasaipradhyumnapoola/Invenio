import React, { useEffect, useState } from 'react'
import { useSessionStore } from '../store/useSessionStore'
import { searchDatasets } from '../lib/api'
import { Database, ExternalLink, Download, Heart, Loader2, Search } from 'lucide-react'

export function Datasets() {
  const { query, packages } = useSessionStore()
  const activeTopic =
    packages?.crossDomainPackage?.domain_a || query || 'machine learning'

  const [searchTerm, setSearchTerm] = useState(activeTopic)
  const [datasets, setDatasets] = useState<any[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const runSearch = async (term: string) => {
    const cleaned = term.trim()
    if (!cleaned) return
    setLoading(true)
    setError(null)
    try {
      const res = await searchDatasets(cleaned, 12)
      setDatasets(res.datasets || [])
      if (res.error) setError(res.error)
    } catch (e: any) {
      setError(e?.message || 'Failed to load datasets')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    setSearchTerm(activeTopic)
    runSearch(activeTopic)
  }, [activeTopic])

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-24">
      <header className="space-y-4">
        <h1 className="text-3xl font-bold flex items-center gap-3">
          <Database className="w-8 h-8 text-primary" />
          Real Research Datasets
        </h1>
        <p className="text-muted-foreground">
          Live public datasets queried from the Hugging Face Hub API — zero mock entries.
        </p>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            runSearch(searchTerm)
          }}
          className="flex gap-3 max-w-xl"
        >
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search Hugging Face datasets..."
            className="flex-1 px-4 py-2 rounded-lg border bg-card focus:outline-none focus:ring-2 focus:ring-primary/50"
          />
          <button
            type="submit"
            disabled={loading}
            className="px-4 py-2 rounded-lg bg-primary text-primary-foreground font-semibold flex items-center gap-2 disabled:opacity-50"
          >
            {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Search className="w-4 h-4" />}
            Search
          </button>
        </form>
      </header>

      {error && (
        <div className="p-4 rounded-lg border border-amber-500/30 bg-amber-500/10 text-amber-300 text-sm">
          Notice: {error}
        </div>
      )}

      {loading ? (
        <div className="py-16 flex items-center justify-center text-muted-foreground gap-3">
          <Loader2 className="w-6 h-6 animate-spin" /> Querying Hugging Face Hub...
        </div>
      ) : datasets.length === 0 ? (
        <div className="p-12 border rounded-lg bg-card text-center text-muted-foreground">
          No matching public datasets found for "{searchTerm}".
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {datasets.map((ds) => (
            <div key={ds.id} className="p-6 border rounded-xl bg-card hover:border-primary/50 transition-colors flex flex-col justify-between">
              <div>
                <h3 className="font-bold text-base text-primary truncate">{ds.name}</h3>
                <p className="text-sm text-muted-foreground mt-2 line-clamp-3">{ds.description}</p>
                <div className="mt-4 flex flex-wrap gap-2">
                  {(ds.tags || []).slice(0, 4).map((tag: string) => (
                    <span key={tag} className="px-2 py-0.5 bg-background border rounded text-[11px] text-muted-foreground font-mono">
                      {tag}
                    </span>
                  ))}
                </div>
              </div>
              <div className="mt-6 pt-4 border-t border-border flex justify-between items-center text-xs text-muted-foreground">
                <div className="flex items-center gap-4">
                  <span className="flex items-center gap-1"><Download className="w-3.5 h-3.5" /> {(ds.downloads || 0).toLocaleString()}</span>
                  <span className="flex items-center gap-1"><Heart className="w-3.5 h-3.5" /> {(ds.likes || 0).toLocaleString()}</span>
                </div>
                <a
                  href={ds.url}
                  target="_blank"
                  rel="noreferrer"
                  className="flex items-center gap-1.5 text-sm font-medium text-primary hover:underline"
                >
                  Open <ExternalLink className="w-3.5 h-3.5" />
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
