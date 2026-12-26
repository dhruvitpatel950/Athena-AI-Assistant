import { api } from './api.ts'

export type Source = { document: string; section: string | null; page_start: number; page_end: number }
/** [S1] in the content is the first source. */
export type Message = { role: 'user' | 'assistant'; content: string; sources?: Source[] }
export type ConversationSummary = { id: number; title: string }
export type Conversation = ConversationSummary & {
  messages: (Message & { status: 'complete' | 'incomplete' })[]
}

export class ChatError extends Error {
  retryable: boolean

  constructor(message: string, retryable = true) {
    super(message)
    this.retryable = retryable
  }
}

async function request(path: string, method = 'GET'): Promise<Response> {
  const response = await api(`/api/v1/conversations${path}`, { method }).catch(() => null)
  if (response?.status === 404) throw new ChatError('This chat does not exist.', false)
  if (!response?.ok) throw new ChatError('Athena is not available. Check that it is running.')
  return response
}

export const listConversations = async (): Promise<ConversationSummary[]> =>
  (await request('')).json()
export const getConversation = async (id: number): Promise<Conversation> =>
  (await request(`/${id}`)).json()
export const deleteConversation = (id: number) => request(`/${id}`, 'DELETE')

/**
 * Send a message, and call a function for each event of the answer.
 * Without an ID, Athena starts a new conversation. Without content, it answers the last question again.
 */
export async function streamChat(
  message: { conversation_id: number | null; content: string | null },
  on: {
    started: (conversationId: number) => void
    token: (text: string) => void
    source: (source: Source) => void
    tool: () => void
  },
  signal: AbortSignal,
): Promise<void> {
  let completed = false
  try {
    const response = await api('/api/v1/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(message),
      signal,
    })
    if (!response.ok || !response.body) {
      throw new ChatError(`Athena could not accept the message (error ${response.status}).`)
    }

    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      const blocks = (buffer + value).split('\n\n')
      // The last block can be incomplete, so keep it for the next read.
      buffer = blocks.pop()!
      for (const block of blocks) {
        const event = block.match(/^event: (.*)$/m)?.[1]
        const data = block.match(/^data: (.*)$/m)?.[1]
        if (!event || !data) continue // a keep-alive comment
        const payload = JSON.parse(data)
        if (event === 'message_started') on.started(payload.conversation_id)
        if (event === 'token') on.token(payload.text)
        if (event === 'source') on.source(payload)
        if (event === 'tool_started') on.tool()
        if (event === 'error') throw new ChatError(payload.message, payload.retryable)
        if (event === 'message_completed') completed = true
      }
    }
  } catch (error) {
    if (signal.aborted) throw new ChatError('You stopped the answer.')
    if (error instanceof ChatError) throw error
    throw new ChatError('Athena is not available. Check that it is running.')
  }
  if (!completed) throw new ChatError('The answer was interrupted.')
}
