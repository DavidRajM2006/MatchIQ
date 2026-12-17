// The assistant answers as a stream of server-sent events over a POST request.
// EventSource only supports GET, so the stream is read with fetch and parsed here.
import { useQuery } from '@tanstack/react-query'
import { ApiError, apiGet, buildUrl } from './client'

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface Source {
  name: string
  licence: string
  url: string
}

export type AssistantEvent =
  | { type: 'status'; text: string }
  | { type: 'text'; text: string }
  | { type: 'reset' }
  | { type: 'done'; sources: Source[]; truncated: boolean }
  | { type: 'error'; code: string; message: string }

export interface AssistantStatus {
  enabled: boolean
  model: string
  tools: number
}

export function useAssistantStatus() {
  return useQuery({
    queryKey: ['assistant-status'],
    queryFn: ({ signal }) => apiGet<AssistantStatus>('/assistant/status', {}, signal),
    staleTime: 5 * 60_000,
  })
}

/** Split an SSE buffer into complete events; returns the parsed events and the leftover. */
export function parseSse(buffer: string): { events: AssistantEvent[]; rest: string } {
  const parts = buffer.split('\n\n')
  const rest = parts.pop() ?? ''
  const events: AssistantEvent[] = []
  for (const part of parts) {
    const data = part
      .split('\n')
      .filter((line) => line.startsWith('data: '))
      .map((line) => line.slice(6))
      .join('\n')
    if (data) events.push(JSON.parse(data) as AssistantEvent)
  }
  return { events, rest }
}

export async function streamChat(
  messages: ChatTurn[],
  onEvent: (event: AssistantEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  let res: Response
  try {
    res = await fetch(buildUrl('/assistant/chat'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({ messages }),
      signal,
    })
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err
    throw new ApiError(0, 'Could not reach the MatchIQ API. Is the backend running?')
  }
  if (!res.ok || !res.body) {
    let message = `Request failed (${res.status})`
    try {
      const body = (await res.json()) as { detail?: unknown }
      if (typeof body.detail === 'string') message = body.detail
    } catch {
      // keep the generic message
    }
    throw new ApiError(res.status, message)
  }
  const reader = res.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    const parsed = parseSse(buffer + value.replaceAll('\r\n', '\n'))
    buffer = parsed.rest
    parsed.events.forEach(onEvent)
  }
}
