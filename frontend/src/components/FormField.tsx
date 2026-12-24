import type { InputHTMLAttributes, ReactNode } from 'react'

interface FormFieldProps {
  label: string
  htmlFor: string
  error?: string
  hint?: string
  children: ReactNode
}

/** A labelled form control with an optional hint and error message. */
export function FormField({ label, htmlFor, error, hint, children }: FormFieldProps) {
  return (
    <div className="form-group">
      <label htmlFor={htmlFor} className="form-label">
        {label}
      </label>
      {children}
      {hint && <p className="form-hint">{hint}</p>}
      {error && (
        <span className="form-error" role="alert">
          {error}
        </span>
      )}
    </div>
  )
}

interface TextFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  name: string
  error?: string
  hint?: string
}

export function TextField({ label, name, error, hint, ...inputProps }: TextFieldProps) {
  return (
    <FormField label={label} htmlFor={name} error={error} hint={hint}>
      <input id={name} name={name} className="form-input" aria-invalid={!!error} {...inputProps} />
    </FormField>
  )
}
