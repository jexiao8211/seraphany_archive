import type { ShippingOption } from '../types'
import { formatPrice } from '../utils/format'

function formatDays({ min_days: min, max_days: max }: ShippingOption): string {
  if (min === null && max === null) return ''
  if (max === null) return `from ${min} days`
  const days = max === 1 ? '1 day' : `${max} days`
  if (min === null) return `up to ${days}`
  return min === max ? days : `${min}–${days}`
}

interface DeliveryOptionsProps {
  options: ShippingOption[]
  selectedId: number | null
  onSelect: (id: number) => void
}

/** Something to choose from only when there is more than one way to deliver. */
export default function DeliveryOptions({ options, selectedId, onSelect }: DeliveryOptionsProps) {
  const renderOption = (option: ShippingOption) => (
    <>
      <span className="delivery-name">
        {option.name}
        {formatDays(option) && <span className="delivery-days">{formatDays(option)}</span>}
      </span>
      <span>{option.price === 0 ? 'Free' : formatPrice(option.price)}</span>
    </>
  )

  if (options.length === 1) return <p className="delivery-option">{renderOption(options[0])}</p>
  return (
    <div role="radiogroup" aria-labelledby="delivery-title">
      <h2 className="card-title" id="delivery-title">
        Delivery
      </h2>
      {options.map((option) => (
        <label key={option.id} className="delivery-option">
          <input
            type="radio"
            name="delivery"
            checked={option.id === selectedId}
            onChange={() => onSelect(option.id)}
          />
          {renderOption(option)}
        </label>
      ))}
    </div>
  )
}
