import type { InputHTMLAttributes, ReactNode, SelectHTMLAttributes } from 'react'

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
      {hint && (
        <p id={`${htmlFor}-hint`} className="form-hint">
          {hint}
        </p>
      )}
      {error && (
        <span id={`${htmlFor}-error`} className="form-error" role="alert">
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
  const describedBy = [error && `${name}-error`, hint && `${name}-hint`].filter(Boolean).join(' ')
  return (
    <FormField label={label} htmlFor={name} error={error} hint={hint}>
      <input
        id={name}
        name={name}
        className="form-input"
        aria-invalid={!!error}
        aria-describedby={describedBy || undefined}
        {...inputProps}
      />
    </FormField>
  )
}

interface SelectFieldProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
  name: string
  error?: string
}

export function SelectField({ label, name, error, ...selectProps }: SelectFieldProps) {
  return (
    <FormField label={label} htmlFor={name} error={error}>
      <select
        id={name}
        name={name}
        className="form-input"
        aria-invalid={!!error}
        aria-describedby={error && `${name}-error`}
        {...selectProps}
      />
    </FormField>
  )
}
