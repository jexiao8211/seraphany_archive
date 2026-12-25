import type { QueryKey, UseQueryResult } from '@tanstack/react-query'
import { useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { flushSync } from 'react-dom'
import { useToast } from '../../contexts/ToastContext'
import { queryKeys } from '../../services/queryKeys'
import { getErrorMessage } from '../../utils/errors'
import { FormError } from '../FormMessage'
import Loading from '../Loading'
import RetryError from '../RetryError'
import { useAdminMutation } from './useAdminMutation'

// Both kinds of rates change what a cart costs, and where the shop delivers.
const CHANGES: QueryKey[] = [queryKeys.config, queryKeys.products.all]

export interface RateFormProps<Rate, Data> {
  /** The rate to edit. Leave out to add one. */
  rate?: Rate
  onSave: (data: Data) => void
  /** The buttons, and why saving failed. */
  children: ReactNode
}

interface RateSectionProps<Rate, Data> {
  title: string
  /** One of them, such as "shipping rate". */
  item: string
  hint?: ReactNode
  emptyMessage: string
  query: UseQueryResult<Rate[]>
  save: (data: Data, id?: number) => Promise<Rate>
  remove: (id: number) => Promise<void>
  /** What to call a rate in questions and labels. */
  getName: (rate: Rate) => string
  renderRate: (rate: Rate, all: Rate[]) => ReactNode
  Form: (props: RateFormProps<Rate, Data>) => ReactNode
}

/** A list of rates that can be added to, edited in place and deleted. */
export default function RateSection<Rate extends { id: number }, Data>({
  title,
  item,
  hint,
  emptyMessage,
  query,
  save,
  remove,
  getName,
  renderRate,
  Form,
}: RateSectionProps<Rate, Data>) {
  const { data: rates, error } = query
  const { showSuccess, showError } = useToast()
  const [editing, setEditing] = useState<number | 'new' | null>(null)
  const addButtonRef = useRef<HTMLButtonElement>(null)

  const saveRate = useAdminMutation({
    mutationFn: ({ data, id }: { data: Data; id?: number }) => save(data, id),
    changes: CHANGES,
    onSuccess: () => {
      showSuccess('Saved')
      close()
    },
  })
  const deleteRate = useAdminMutation({
    mutationFn: remove,
    changes: CHANGES,
    onSuccess: () => {
      showSuccess('Deleted')
      addButtonRef.current?.focus()
    },
    onError: (err) => showError(getErrorMessage(err, `Could not delete the ${item}.`)),
  })

  // The form's own buttons are gone once it closes, so the focus needs a new place.
  const close = () => {
    flushSync(() => setEditing(null))
    addButtonRef.current?.focus()
  }

  const open = (which: number | 'new') => {
    saveRate.reset()
    setEditing(which)
  }

  if (!rates) {
    if (!error) return <Loading />
    return <RetryError title={`Could not load the ${item}s`} query={query} />
  }

  // Someone else may have deleted the rate that was being edited.
  const isFormOpen = editing === 'new' || rates.some(({ id }) => id === editing)

  const cancel = () => {
    saveRate.reset()
    close()
  }

  const renderForm = (rate?: Rate) => (
    <Form rate={rate} onSave={(data) => saveRate.mutate({ data, id: rate?.id })}>
      <FormError error={saveRate.error} fallback={`Could not save the ${item}.`} />
      <div className="admin-row-actions">
        <button type="submit" disabled={saveRate.isPending} className="button primary small">
          Save
        </button>
        {/* The answer closes the form that is open, so that has to stay the one being saved. */}
        <button
          type="button"
          onClick={cancel}
          disabled={saveRate.isPending}
          className="button secondary small"
        >
          Cancel
        </button>
      </div>
    </Form>
  )

  return (
    <section className="card">
      <h2 className="card-title">{title}</h2>
      {hint}
      {rates.length === 0 && <p className="admin-muted">{emptyMessage}</p>}
      <ul className="admin-rates">
        {rates.map((rate) => (
          <li key={rate.id}>
            {editing === rate.id ? (
              renderForm(rate)
            ) : (
              <div className="admin-rate">
                <div className="admin-rate-text">{renderRate(rate, rates)}</div>
                <div className="admin-row-actions">
                  <button
                    className="text-link"
                    disabled={saveRate.isPending}
                    onClick={() => open(rate.id)}
                    aria-label={`Edit ${getName(rate)}`}
                  >
                    Edit
                  </button>
                  <button
                    className="text-link"
                    disabled={deleteRate.isPending}
                    onClick={() => {
                      if (window.confirm(`Delete ${getName(rate)}? Past orders don't change.`)) {
                        deleteRate.mutate(rate.id)
                      }
                    }}
                    aria-label={`Delete ${getName(rate)}`}
                  >
                    Delete
                  </button>
                </div>
              </div>
            )}
          </li>
        ))}
        {editing === 'new' && <li>{renderForm()}</li>}
      </ul>
      {!isFormOpen && (
        <>
          <FormError error={saveRate.error} fallback={`Could not save the ${item}.`} />
          <button ref={addButtonRef} className="button secondary small" onClick={() => open('new')}>
            Add {item}
          </button>
        </>
      )}
    </section>
  )
}
