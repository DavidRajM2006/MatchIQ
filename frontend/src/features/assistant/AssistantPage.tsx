import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import { ApiError } from '../../api/client'
import { type AssistantEvent, type ChatTurn, type Source, streamChat, useAssistantStatus } from '../../api/assistant'
import { Markdown } from './Markdown'

interface Exchange {
  question: string
  answer: string
  status: string[]
  sources: Source[]
  truncated: boolean
  error: string | null
  done: boolean
}

const EXAMPLES = {
  Cricket: [
    'Compare Rohit Sharma and Virat Kohli in T20Is',
    'Who has taken the most IPL wickets?',
    "What is India's head-to-head record against Australia in ODIs?",
  ],
  Football: [
    'Who were the top scorers at the 2022 World Cup?',
    'How did Lamine Yamal play at Euro 2024?',
    'Show the group tables from Euro 2024',
  ],
}

// The server accepts up to 20 messages; keep the most recent completed exchanges.
const MAX_HISTORY_EXCHANGES = 9
const MAX_QUESTION = 1000

function history(exchanges: Exchange[]): ChatTurn[] {
  return exchanges
    .filter((e) => e.done && !e.error && e.answer.trim())
    .slice(-MAX_HISTORY_EXCHANGES)
    .flatMap((e) => [
      { role: 'user' as const, content: e.question },
      { role: 'assistant' as const, content: e.answer },
    ])
}

export function AssistantPage() {
  const status = useAssistantStatus()
  const [exchanges, setExchanges] = useState<Exchange[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const abort = useRef<AbortController | null>(null)
  const bottom = useRef<HTMLDivElement>(null)

  useEffect(() => () => abort.current?.abort(), [])
  useEffect(() => {
    bottom.current?.scrollIntoView?.({ block: 'end' })
  }, [exchanges])

  function update(fn: (e: Exchange) => Exchange) {
    setExchanges((list) => [...list.slice(0, -1), fn(list[list.length - 1])])
  }

  function apply(event: AssistantEvent) {
    update((e) => {
      switch (event.type) {
        case 'status':
          return { ...e, status: [...e.status, event.text] }
        case 'text':
          return { ...e, answer: e.answer + event.text }
        case 'reset':
          return { ...e, answer: '' }
        case 'done':
          return { ...e, sources: event.sources, truncated: event.truncated, done: true }
        case 'error':
          return { ...e, error: event.message, done: true }
      }
    })
  }

  async function ask(question: string) {
    const q = question.trim().slice(0, MAX_QUESTION)
    if (!q || busy) return
    const previous = history(exchanges)
    setExchanges((list) => [
      ...list,
      { question: q, answer: '', status: [], sources: [], truncated: false, error: null, done: false },
    ])
    setInput('')
    setBusy(true)
    const controller = new AbortController()
    abort.current = controller
    try {
      await streamChat([...previous, { role: 'user', content: q }], apply, controller.signal)
      update((e) => (e.done ? e : { ...e, error: 'The answer was cut off. Please try again.', done: true }))
    } catch (err) {
      const stopped = err instanceof DOMException && err.name === 'AbortError'
      const message = stopped ? 'Stopped.' : err instanceof ApiError ? err.message : 'Something went wrong.'
      update((e) => ({ ...e, error: message, done: true }))
    } finally {
      setBusy(false)
      abort.current = null
    }
  }

  function onSubmit(e: FormEvent) {
    e.preventDefault()
    void ask(input)
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      void ask(input)
    }
  }

  const disabled = status.data?.enabled === false

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">Ask MatchIQ</h1>
          <p className="mt-1 text-sm text-slate-600">
            Questions about cricket and football, answered from MatchIQ's own data by an AI
            assistant (Claude). Answers can contain mistakes: check important figures on the
            statistics pages.
          </p>
        </div>
        {exchanges.length > 0 && (
          <button
            type="button"
            onClick={() => {
              abort.current?.abort()
              setExchanges([])
            }}
            className="rounded-md px-3 py-1.5 text-sm font-medium ring-1 ring-slate-300 hover:bg-slate-50"
          >
            New conversation
          </button>
        )}
      </header>

      {disabled && (
        <p role="alert" className="rounded-lg border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900">
          The assistant is turned off on this server.
        </p>
      )}

      {exchanges.length === 0 && !disabled && (
        <section aria-label="Example questions" className="grid gap-4 sm:grid-cols-2">
          {Object.entries(EXAMPLES).map(([sport, questions]) => (
            <div key={sport} className="rounded-lg border border-slate-200 bg-white p-4">
              <h2 className="text-sm font-semibold text-slate-700">{sport}</h2>
              <ul className="mt-2 space-y-1.5">
                {questions.map((q) => (
                  <li key={q}>
                    <button
                      type="button"
                      onClick={() => void ask(q)}
                      className="text-left text-sm text-emerald-700 hover:underline"
                    >
                      {q}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </section>
      )}

      <div className="space-y-6" aria-live="polite" aria-busy={busy}>
        {exchanges.map((e, i) => (
          <ExchangeView
            key={i}
            exchange={e}
            onRetry={i === exchanges.length - 1 && !busy ? () => void ask(e.question) : undefined}
          />
        ))}
        <div ref={bottom} />
      </div>

      <form onSubmit={onSubmit} className="sticky bottom-4 rounded-lg border border-slate-300 bg-white p-2 shadow-sm">
        <label htmlFor="assistant-question" className="sr-only">
          Your question
        </label>
        <textarea
          id="assistant-question"
          rows={2}
          maxLength={MAX_QUESTION}
          value={input}
          disabled={disabled}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder="Ask about players, teams, matches or tournaments…"
          className="w-full resize-none border-0 px-2 py-1 text-sm focus:outline-none focus:ring-0"
        />
        <div className="flex items-center justify-between gap-3 px-2">
          <span className="text-xs text-slate-500">Enter to send · Shift+Enter for a new line</span>
          {busy ? (
            <button
              type="button"
              onClick={() => abort.current?.abort()}
              className="rounded-md px-4 py-1.5 text-sm font-medium ring-1 ring-slate-300 hover:bg-slate-50"
            >
              Stop
            </button>
          ) : (
            <button
              type="submit"
              disabled={disabled || !input.trim()}
              className="rounded-md bg-emerald-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
            >
              Ask
            </button>
          )}
        </div>
      </form>
    </div>
  )
}

function ExchangeView({ exchange: e, onRetry }: { exchange: Exchange; onRetry?: () => void }) {
  return (
    <article className="space-y-3" aria-label={`Question: ${e.question}`}>
      <p className="ml-auto w-fit max-w-[85%] whitespace-pre-wrap rounded-lg bg-emerald-600 px-4 py-2 text-sm text-white">
        {e.question}
      </p>
      <div className="rounded-lg border border-slate-200 bg-white px-4 py-3 text-sm text-slate-800">
        {e.status.length > 0 && (
          <ul className="mb-2 space-y-0.5 text-xs text-slate-500" aria-label="Lookups">
            {e.status.map((s, k) => (
              <li key={k}>✓ {s}</li>
            ))}
          </ul>
        )}
        {e.answer && <Markdown text={e.answer} />}
        {!e.done && !e.answer && (
          <p role="status" className="flex items-center gap-2 text-slate-500">
            <span className="h-3 w-3 animate-spin rounded-full border-2 border-slate-300 border-t-emerald-600" />
            Thinking…
          </p>
        )}
        {e.truncated && <p className="mt-2 text-xs text-amber-700">The answer was too long and was cut short.</p>}
        {e.error && (
          <div role="alert" className="mt-2 flex flex-wrap items-center gap-3 text-rose-800">
            <span>{e.error}</span>
            {onRetry && (
              <button type="button" onClick={onRetry} className="text-sm font-medium underline">
                Try again
              </button>
            )}
          </div>
        )}
        {e.done && !e.error && (
          <p className="mt-3 border-t border-slate-100 pt-2 text-xs text-slate-500">
            {e.sources.length > 0 ? (
              <>
                Data:{' '}
                {e.sources.map((s, k) => (
                  <span key={s.name}>
                    {k > 0 && ', '}
                    {s.name} ({s.licence})
                  </span>
                ))}
                {' · '}
              </>
            ) : (
              'No statistics were looked up for this answer. · '
            )}
            AI-generated ·{' '}
            <Link to="/sources" className="underline hover:text-slate-700">
              About the data
            </Link>
          </p>
        )}
      </div>
    </article>
  )
}
