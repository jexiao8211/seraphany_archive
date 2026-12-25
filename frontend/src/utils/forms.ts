import type { FormEvent } from 'react'

/** A form handler that runs this instead of loading a new page. */
export const onSubmit = (run: () => void) => (event: FormEvent) => {
  event.preventDefault()
  run()
}
