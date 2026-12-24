import { useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { sendMessage } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { MessageTopic, NewMessage } from '../types'
import { FormField, TextField } from './FormField'
import { FormError, FormSuccess } from './FormMessage'

const TOPICS: Array<{ value: MessageTopic; label: string }> = [
  { value: 'general', label: 'A question' },
  { value: 'rental', label: 'Renting a piece' },
  { value: 'appointment', label: 'Visiting the showroom' },
]

/** Sends the shop a message. Leave out `topic` to let the visitor choose one. */
export default function ContactForm({ topic }: { topic?: MessageTopic }) {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const [typed, setTyped] = useState<Partial<NewMessage>>({})
  const set = (change: Partial<NewMessage>) => setTyped({ ...typed, ...change })

  const message: NewMessage = {
    topic: topic ?? 'general',
    name: user ? `${user.first_name} ${user.last_name}` : '',
    email: user?.email ?? '',
    message: '',
    ...typed,
  }
  const hasDate = message.topic !== 'general'

  const send = useSingleMutation({
    mutationFn: () =>
      sendMessage({
        ...message,
        preferred_date: (hasDate && message.preferred_date) || undefined,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.admin.all }),
  })

  if (send.isSuccess) {
    return <FormSuccess>Thank you. We'll reply to {message.email}.</FormSuccess>
  }

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    send.mutate()
  }

  return (
    <form onSubmit={handleSubmit} className="contact-form">
      {!topic && (
        <FormField label="About" htmlFor="topic">
          <select
            id="topic"
            className="form-input"
            value={message.topic}
            onChange={(event) => set({ topic: event.target.value as MessageTopic })}
          >
            {TOPICS.map(({ value, label }) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </FormField>
      )}
      <div className="form-row">
        <TextField
          label="Name"
          name="name"
          autoComplete="name"
          maxLength={100}
          value={message.name}
          onChange={(event) => set({ name: event.target.value })}
          required
        />
        <TextField
          label="Email"
          name="email"
          type="email"
          autoComplete="email"
          value={message.email}
          onChange={(event) => set({ email: event.target.value })}
          required
        />
      </div>
      {hasDate && (
        <TextField
          label="Preferred date (optional)"
          name="preferred_date"
          type="date"
          min={new Date().toLocaleDateString('sv-SE')} // today here, as YYYY-MM-DD
          value={message.preferred_date ?? ''}
          onChange={(event) => set({ preferred_date: event.target.value })}
        />
      )}
      <FormField label="Message" htmlFor="message">
        <textarea
          id="message"
          className="form-input"
          rows={5}
          maxLength={5000}
          value={message.message}
          onChange={(event) => set({ message: event.target.value })}
          required
        />
      </FormField>
      <FormError error={send.error} fallback="Could not send your message. Please try again." />
      <button type="submit" disabled={send.isPending} className="button primary">
        {send.isPending ? 'Sending...' : 'Send'}
      </button>
    </form>
  )
}
