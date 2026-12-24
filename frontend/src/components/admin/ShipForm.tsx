import { useState } from 'react'
import type { FormEvent } from 'react'
import { useShopConfig } from '../../hooks/useShopConfig'
import type { Order, Shipment } from '../../types'
import { FormField, TextField } from '../FormField'
import Loading from '../Loading'
import { readForm } from './fields'

const OTHER = 'other'

interface ShipFormProps {
  order: Order
  submitLabel: string
  hint: string
  isSaving: boolean
  onSubmit: (shipment: Shipment) => void
}

/** Carrier and tracking number. Both may stay empty. */
export default function ShipForm(props: ShipFormProps) {
  const { data: config, isPending } = useShopConfig()
  if (isPending) return <Loading />
  return <Fields {...props} carriers={config?.carriers ?? []} />
}

function Fields({
  order,
  submitLabel,
  hint,
  isSaving,
  onSubmit,
  carriers,
}: ShipFormProps & { carriers: string[] }) {
  const saved = order.carrier ?? ''
  const isListed = saved === '' || carriers.includes(saved)
  const [carrier, setCarrier] = useState(isListed ? saved : OTHER)

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const read = readForm(event.currentTarget)
    onSubmit({
      carrier: carrier === OTHER ? read('other_carrier') : carrier,
      tracking_number: read('tracking_number'),
    })
  }

  return (
    <form onSubmit={handleSubmit}>
      <div className="form-row">
        <FormField label="Carrier" htmlFor="carrier">
          <select
            id="carrier"
            value={carrier}
            onChange={(event) => setCarrier(event.target.value)}
            className="form-input"
          >
            <option value="">None</option>
            {carriers.map((name) => (
              <option key={name}>{name}</option>
            ))}
            <option value={OTHER}>Other</option>
          </select>
        </FormField>
        <TextField
          label="Tracking number"
          name="tracking_number"
          defaultValue={order.tracking_number ?? ''}
          maxLength={100}
          autoComplete="off"
        />
      </div>
      {carrier === OTHER && (
        <TextField
          label="Carrier name"
          name="other_carrier"
          defaultValue={isListed ? '' : saved}
          maxLength={50}
        />
      )}
      <button type="submit" disabled={isSaving} className="button primary">
        {submitLabel}
      </button>
      <p className="form-hint">{hint}</p>
    </form>
  )
}
