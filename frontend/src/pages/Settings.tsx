import React, { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Settings as SettingsIcon, Key, Clock, Trash2, CheckCircle2, Sparkles } from 'lucide-react'
import { useSessionStore } from '../store/useSessionStore'

export function Settings() {
  const navigate = useNavigate()
  const { llmProvider, llmApiKey, maxYear, savedSessions, updateSettings, clearHistory, loadSession } =
    useSessionStore()

  const [provider, setProvider] = useState<'none' | 'gemini' | 'openai'>(llmProvider)
  const [apiKey, setApiKey] = useState(llmApiKey)
  const [yearCutoff, setYearCutoff] = useState<string>(maxYear ? String(maxYear) : '')
  const [savedNotice, setSavedNotice] = useState(false)

  const handleSave = (e: React.FormEvent) => {
    e.preventDefault()
    updateSettings({
      llmProvider: provider,
      llmApiKey: apiKey.trim(),
      defaultMaxYear: yearCutoff ? Number(yearCutoff) : null,
    })
    setSavedNotice(true)
    setTimeout(() => setSavedNotice(false), 2500)
  }

  return (
    <div className="max-w-4xl mx-auto space-y-10 pb-24">
      <header>
        <h1 className="text-3xl font-bold flex items-center gap-3">
          <SettingsIcon className="w-8 h-8 text-primary" />
          Settings &amp; Discovery History
        </h1>
        <p className="text-muted-foreground mt-2">
          Invenio runs 100% deterministically without an API key. Optionally connect Gemini or OpenAI for richer Rosetta Stone mappings and Skeptic critiques (stored only in your browser).
        </p>
      </header>

      <form onSubmit={handleSave} className="p-6 rounded-xl border bg-card space-y-6">
        <h2 className="text-lg font-bold flex items-center gap-2">
          <Key className="w-5 h-5 text-amber-400" /> Optional LLM Synthesis Upgrade
        </h2>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <label className="space-y-1.5 text-sm">
            <span className="text-muted-foreground font-medium">Provider</span>
            <select
              value={provider}
              onChange={(e) => setProvider(e.target.value as 'none' | 'gemini' | 'openai')}
              className="w-full px-3 py-2 rounded-lg border bg-background"
            >
              <option value="none">Deterministic Only (No API Key)</option>
              <option value="gemini">Google Gemini (gemini-2.0-flash)</option>
              <option value="openai">OpenAI (gpt-4o-mini)</option>
            </select>
          </label>

          <label className="space-y-1.5 text-sm">
            <span className="text-muted-foreground font-medium">Default Time-Travel Cutoff Year</span>
            <input
              type="number"
              min={1950}
              max={2030}
              placeholder="Blank = Present day"
              value={yearCutoff}
              onChange={(e) => setYearCutoff(e.target.value)}
              className="w-full px-3 py-2 rounded-lg border bg-background"
            />
          </label>
        </div>

        {provider !== 'none' && (
          <label className="block space-y-1.5 text-sm">
            <span className="text-muted-foreground font-medium">
              {provider === 'gemini' ? 'Gemini API Key' : 'OpenAI API Key'} (stored in localStorage only)
            </span>
            <input
              type="password"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value)}
              placeholder={provider === 'gemini' ? 'AIza...' : 'sk-...'}
              className="w-full px-3 py-2 rounded-lg border bg-background font-mono"
            />
          </label>
        )}

        <div className="flex items-center gap-4">
          <button
            type="submit"
            className="px-5 py-2.5 rounded-lg bg-primary text-primary-foreground font-semibold flex items-center gap-2 hover:bg-primary/90"
          >
            <Sparkles className="w-4 h-4" /> Save Preferences
          </button>
          {savedNotice && (
            <span className="text-sm text-emerald-400 flex items-center gap-1.5">
              <CheckCircle2 className="w-4 h-4" /> Saved locally
            </span>
          )}
        </div>
      </form>

      <section className="p-6 rounded-xl border bg-card space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold flex items-center gap-2">
            <Clock className="w-5 h-5 text-cyan-400" /> Saved Discovery Sessions ({savedSessions.length})
          </h2>
          {savedSessions.length > 0 && (
            <button
              type="button"
              onClick={clearHistory}
              className="text-xs text-rose-400 hover:underline flex items-center gap-1"
            >
              <Trash2 className="w-3.5 h-3.5" /> Clear History
            </button>
          )}
        </div>

        {savedSessions.length === 0 ? (
          <p className="text-sm text-muted-foreground">No saved discoveries yet. Run a cross-domain query on the Dashboard.</p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {savedSessions.map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  loadSession(s.domainA, { domainB: s.domainB, autoDiscover: false, maxYear: s.maxYear })
                  navigate('/dashboard')
                }}
                className="p-4 rounded-lg border bg-background/60 hover:border-primary/50 text-left transition-colors space-y-1"
              >
                <div className="font-semibold text-sm text-foreground">
                  {s.domainA} ↔ {s.domainB}
                  {s.maxYear ? <span className="ml-2 text-[11px] text-amber-400">(≤ {s.maxYear})</span> : null}
                </div>
                <div className="text-xs text-muted-foreground flex items-center gap-3 flex-wrap">
                  <span>Opp: {Math.round(s.opportunityScore * 100)}%</span>
                  <span className="capitalize">{s.maturityStage}</span>
                  <span>{s.verdict}</span>
                </div>
              </button>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
