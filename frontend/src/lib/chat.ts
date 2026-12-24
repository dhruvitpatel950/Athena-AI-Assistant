export type Message = { role: 'user' | 'assistant'; content: string }

export class ChatError extends Error {
  retryable: boolean

  constructor(message: string, retryable = true) {
    super(message)
    this.retryable = retryable
  }
}

/** Send the conversation, and call onToken for each piece of the answer. */
export async function streamChat(
  messages: Message[],
  onToken: (text: string) => void,
  signal: AbortSignal,
): Promise<void> {
  let completed = false
  try {
    const response = await fetch('/api/v1/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages }),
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
        if (event === 'token') onToken(payload.text)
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
