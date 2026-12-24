import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { THIS_YEAR } from '@/components/discovery/TopicForm'
import { capitalise } from '@/components/discovery/types'
import { Page } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'

export function Settings() {
  const navigate = useNavigate()
  const { llmProvider, llmApiKey, maxYear, savedSessions, updateSettings, clearHistory, loadSession } = useSessionStore()
  const [provider, setProvider] = useState(llmProvider)
  const [apiKey, setApiKey] = useState(llmApiKey)
  const [year, setYear] = useState(maxYear ? String(maxYear) : '')
  const [saved, setSaved] = useState(false)

  return (
    <Page title="Settings">
      <div className="grid gap-12 lg:grid-cols-[1.2fr_1fr]">
        <form
          className="space-y-6"
          onChange={() => setSaved(false)}
          onSubmit={(e) => {
            e.preventDefault()
            updateSettings({ llmProvider: provider, llmApiKey: apiKey.trim(), defaultMaxYear: year ? Number(year) : null })
            setSaved(true)
          }}
        >
          <div>
            <h2 className="text-2xl">AI for the agents</h2>
            <p className="mt-1 text-muted-foreground">
              Without a key the agents follow rules and make suggestions. With one they write real predictions, translate concepts and argue against their own ideas.
            </p>
          </div>
          <label className="block space-y-1.5">
            <span className="font-semibold">Provider</span>
            <select value={provider} onChange={(e) => setProvider(e.target.value as typeof provider)} className="field">
              <option value="none">None, use rules</option>
              <option value="gemini">Google Gemini</option>
              <option value="openai">OpenAI</option>
            </select>
          </label>
          {provider !== 'none' && (
            <label className="block space-y-1.5">
              <span className="font-semibold">{provider === 'gemini' ? 'Gemini' : 'OpenAI'} API key</span>
              <input type="password" autoComplete="off" value={apiKey} onChange={(e) => setApiKey(e.target.value)} className="field" />
              <span className="block text-[15px] text-muted-foreground">Kept in this browser. It is sent to the Invenio server with each search so the agents can use it.</span>
            </label>
          )}
          <label className="block space-y-1.5">
            <span className="font-semibold">Usual cutoff year</span>
            <input type="number" min={1900} max={THIS_YEAR} value={year} onChange={(e) => setYear(e.target.value)} className="field" />
            <span className="block text-[15px] text-muted-foreground">Leave empty to use everything known today.</span>
          </label>
          <div className="flex items-center gap-4">
            <button className="btn btn-primary">Save settings</button>
            <span role="status" className="font-semibold">{saved && 'Settings saved'}</span>
          </div>
        </form>

        <section>
          <div className="flex items-center justify-between gap-4">
            <h2 className="text-2xl">Recent topics</h2>
            {savedSessions.length > 0 && <button type="button" className="link min-h-11" onClick={clearHistory}>Clear all</button>}
          </div>
          {savedSessions.length === 0 ? (
            <p className="mt-2 text-muted-foreground">Topics you explore are listed here.</p>
          ) : (
            <ul className="mt-2">
              {savedSessions.map((s) => (
                <li key={s.id}>
                  <button type="button" className="w-full border-t py-3 text-left hover:bg-secondary" onClick={() => { loadSession(s.topic, { maxYear: s.maxYear }); navigate('/dashboard') }}>
                    <span className="block font-semibold">{capitalise(s.topic)}{s.maxYear ? `, up to ${s.maxYear}` : ''}</span>
                    <span className="text-[15px] text-muted-foreground">{s.possibilitiesCount} {s.possibilitiesCount === 1 ? 'idea' : 'ideas'}{s.topEmergent && `, first: ${s.topEmergent}`}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </Page>
  )
}
