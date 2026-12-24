/** Reads and checks what was typed in the admin forms. The rules mirror the API's. */

/** Reads trimmed values from a submitted form. A field that is not there is empty. */
export function readForm(form: HTMLFormElement) {
  const data = new FormData(form)
  return (name: string) => String(data.get(name) ?? '').trim()
}

export const isPrice = (text: string): boolean => /^\d{1,8}(\.\d{1,2})?$/.test(text)

export const isWholeNumber = (text: string, max: number): boolean =>
  /^\d+$/.test(text) && Number(text) <= max

export const toNumberOrNull = (text: string): number | null => (text ? Number(text) : null)

/** Moves to the first field with a problem. List the problems in the order of the form. */
export function focusFirst(form: HTMLFormElement, errors: object): void {
  const [name] = Object.keys(errors)
  if (name) form.querySelector<HTMLElement>(`#${name}`)?.focus()
}
