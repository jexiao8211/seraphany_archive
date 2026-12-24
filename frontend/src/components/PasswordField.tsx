import { useState } from 'react'
import type { InputHTMLAttributes } from 'react'
import { MIN_PASSWORD_LENGTH } from '../config/constants'
import { FormField } from './FormField'

interface PasswordFieldProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  name: string
  /** For choosing a password, instead of giving the one you have. */
  isNew?: boolean
}

/** A password that can be made visible, so that it only has to be typed once. */
export default function PasswordField({
  label,
  name,
  isNew = false,
  ...inputProps
}: PasswordFieldProps) {
  const [isVisible, setIsVisible] = useState(false)
  return (
    <FormField
      label={label}
      htmlFor={name}
      hint={isNew ? `At least ${MIN_PASSWORD_LENGTH} characters` : undefined}
    >
      <div className="password-field">
        <input
          id={name}
          name={name}
          type={isVisible ? 'text' : 'password'}
          className="form-input"
          autoComplete={isNew ? 'new-password' : 'current-password'}
          aria-describedby={isNew ? `${name}-hint` : undefined}
          minLength={isNew ? MIN_PASSWORD_LENGTH : undefined}
          maxLength={isNew ? 100 : undefined}
          required
          {...inputProps}
        />
        <button
          type="button"
          className="password-toggle"
          onClick={() => setIsVisible(!isVisible)}
          aria-label={`${isVisible ? 'Hide' : 'Show'} ${label.toLowerCase()}`}
        >
          {isVisible ? 'Hide' : 'Show'}
        </button>
      </div>
    </FormField>
  )
}
