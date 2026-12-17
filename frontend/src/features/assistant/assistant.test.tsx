import { fireEvent, render, screen, waitFor, within } from '@testing-library/react'
import { vi } from 'vitest'
import { parseSse } from '../../api/assistant'
import { renderRoute } from '../../test/utils'
import { Markdown } from './Markdown'

function sse(...events: object[]): string {
  return events.map((e) => `event: ${(e as { type: string }).type}\ndata: ${JSON.stringify(e)}\n\n`).join('')
}

function askQuestion(box: HTMLElement, text: string) {
  fireEvent.change(box, { target: { value: text } })
  fireEvent.keyDown(box, { key: 'Enter' })
}

/** Status endpoint plus a scripted chat stream; records the chat request bodies. */
function mockAssistant(stream: string | { status: number; body: object }, enabled = true) {
  const bodies: unknown[] = []
  const fn = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = new URL(String(input), 'http://localhost')
    if (url.pathname === '/api/v1/assistant/status') {
      return Response.json({ enabled, model: 'claude-opus-5-5', tools: 21 })
    }
    if (url.pathname === '/api/v1/assistant/chat') {
      bodies.push(JSON.parse(String(init?.body)))
      if (typeof stream !== 'string') return Response.json(stream.body, { status: stream.status })
      return new Response(stream, { headers: { 'Content-Type': 'text/event-stream' } })
    }
    return Response.json({ detail: 'not mocked' }, { status: 404 })
  })
  vi.stubGlobal('fetch', fn)
  return bodies
}

const ANSWER = sse(
  { type: 'text', text: 'Let me look.' },
  { type: 'reset' },
  { type: 'status', text: 'Ranking football players by goals' },
  { type: 'text', text: '**Kylian Mbappé** scored ' },
  { type: 'text', text: '8 goals.\n\n| Player | Goals |\n|---|---|\n| Mbappé | 8 |' },
  { type: 'done', sources: [{ name: 'StatsBomb Open Data', licence: 'attribution', url: 'x' }], truncated: false },
)

describe('assistant', () => {
  it('parses server-sent events split across chunks', () => {
    const text = sse({ type: 'text', text: 'a' }, { type: 'done', sources: [], truncated: false })
    const first = parseSse(text.slice(0, 30))
    expect(first.events).toEqual([])
    const second = parseSse(first.rest + text.slice(30))
    expect(second.events.map((e) => e.type)).toEqual(['text', 'done'])
    expect(second.rest).toBe('')
  })

  it('renders markdown safely: tables and bold, never raw HTML', () => {
    render(<Markdown text={'**Bold** <img src=x onerror=alert(1)>\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n- one\n- two'} />)
    expect(screen.getByText('Bold').tagName).toBe('STRONG')
    expect(screen.getByText(/<img src=x/)).toBeInTheDocument() // shown as text
    expect(document.querySelector('img')).toBeNull()
    expect(screen.getByRole('table')).toHaveTextContent('AB12')
    expect(screen.getAllByRole('listitem')).toHaveLength(2)
  })

  it('streams an answer with lookups and data sources', async () => {
    const bodies = mockAssistant(ANSWER)
    renderRoute('/assistant')
    fireEvent.click(await screen.findByRole('button', { name: 'Who were the top scorers at the 2022 World Cup?' }))

    const article = await screen.findByRole('article', { name: /top scorers/ })
    await within(article).findByText(/StatsBomb Open Data/)
    expect(within(article).getByText('Kylian Mbappé').tagName).toBe('STRONG')
    expect(within(article).queryByText('Let me look.')).toBeNull() // reset removed the preamble
    expect(within(article).getByText('✓ Ranking football players by goals')).toBeInTheDocument()
    expect(within(article).getByRole('table')).toHaveTextContent('Mbappé8')
    expect(within(article).getByText(/AI-generated/)).toBeInTheDocument()
    expect(bodies[0]).toEqual({
      messages: [{ role: 'user', content: 'Who were the top scorers at the 2022 World Cup?' }],
    })
  })

  it('sends earlier answers as context for follow-up questions', async () => {
    const bodies = mockAssistant(ANSWER)
    renderRoute('/assistant')
    const box = await screen.findByRole('textbox', { name: 'Your question' })
    askQuestion(box, 'Top scorer?')
    await screen.findByText(/StatsBomb Open Data/)
    askQuestion(box, 'And assists?')
    await waitFor(() => expect(bodies).toHaveLength(2))
    expect(bodies[1]).toEqual({
      messages: [
        { role: 'user', content: 'Top scorer?' },
        { role: 'assistant', content: expect.stringContaining('8 goals') },
        { role: 'user', content: 'And assists?' },
      ],
    })
  })

  it('shows errors from the stream and from the server, with a retry', async () => {
    mockAssistant(sse({ type: 'error', code: 'not_configured', message: 'Not connected to the Claude API.' }))
    renderRoute('/assistant')
    askQuestion(await screen.findByRole('textbox', { name: 'Your question' }), 'Hi')
    expect(await screen.findByRole('alert')).toHaveTextContent('Not connected to the Claude API.')
    expect(screen.getByRole('button', { name: 'Try again' })).toBeInTheDocument()
  })

  it('shows the hourly limit message', async () => {
    mockAssistant({ status: 429, body: { detail: 'Question limit reached for this hour.' } })
    renderRoute('/assistant')
    askQuestion(await screen.findByRole('textbox', { name: 'Your question' }), 'Hi')
    expect(await screen.findByRole('alert')).toHaveTextContent('Question limit reached for this hour.')
  })

  it('says when the assistant is turned off', async () => {
    mockAssistant('', false)
    renderRoute('/assistant')
    expect(await screen.findByText('The assistant is turned off on this server.')).toBeInTheDocument()
    expect(screen.getByRole('textbox', { name: 'Your question' })).toBeDisabled()
  })
})
