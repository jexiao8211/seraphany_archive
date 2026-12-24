import type { ReactNode } from 'react'
import { getErrorMessage } from '../utils/errors'

/** Moves keyboards and screen readers to the message as soon as it appears. */
const takeFocus = (element: HTMLElement | null) => element?.focus()

/** Why sending a form failed. Shows nothing while there is no error. */
export function FormError({ error, fallback }: { error: Error | null; fallback: string }) {
  if (!error) return null
  return (
    <div className="form-alert" role="alert" tabIndex={-1} ref={takeFocus}>
      {getErrorMessage(error, fallback)}
    </div>
  )
}

/** Takes the place of a form once it has been sent. */
export function FormSuccess({ children }: { children: ReactNode }) {
  return (
    <p className="form-success" role="status" tabIndex={-1} ref={takeFocus}>
      {children}
    </p>
  )
}
