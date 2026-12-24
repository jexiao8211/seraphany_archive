import { useQuery } from '@tanstack/react-query'
import AdminPage from '../../components/admin/AdminPage'
import RateSection from '../../components/admin/RateSection'
import ShippingRateForm from '../../components/admin/ShippingRateForm'
import TaxRateForm from '../../components/admin/TaxRateForm'
import {
  deleteShippingRate,
  deleteTaxRate,
  getShippingRates,
  getTaxRates,
  saveShippingRate,
  saveTaxRate,
} from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { ShippingRate, TaxRate } from '../../types'
import { formatPrice, getCountryName } from '../../utils/format'

const MAX_NAMED = 5

const getTaxPlace = ({ country, state }: TaxRate) =>
  [state, getCountryName(country)].filter(Boolean).join(', ')

function formatDays({ min_days: min, max_days: max }: ShippingRate): string {
  if (min === null && max === null) return ''
  if (min === null) return `up to ${max} days`
  if (max === null) return `from ${min} days`
  return min === max ? `${min} days` : `${min} to ${max} days`
}

function RateCountries({ rate, all }: { rate: ShippingRate; all: ShippingRate[] }) {
  if (rate.countries.length === 0) {
    const others = all.some(({ countries, is_active }) => is_active && countries.length > 0)
    return <div>{others ? 'Everywhere else' : 'Everywhere'}</div>
  }
  const names = rate.countries.map(getCountryName).join(', ')
  if (rate.countries.length <= MAX_NAMED) return <div>{names}</div>
  return (
    <details className="admin-more">
      <summary>{rate.countries.length} countries</summary>
      {names}
    </details>
  )
}

function renderShippingRate(rate: ShippingRate, all: ShippingRate[]) {
  const facts = [
    rate.price === 0 ? 'Free' : formatPrice(rate.price),
    rate.free_over !== null && `free from ${formatPrice(rate.free_over)}`,
    formatDays(rate),
  ]
  return (
    <>
      <strong>{rate.name}</strong> {!rate.is_active && <span className="badge">Off</span>}
      <RateCountries rate={rate} all={all} />
      <div className="admin-muted">{facts.filter(Boolean).join(' · ')}</div>
    </>
  )
}

const renderTaxRate = (rate: TaxRate) => (
  <>
    <strong>{getTaxPlace(rate)}</strong>
    <div className="admin-muted">
      {rate.percent}%{rate.applies_to_shipping && ', shipping too'}
    </div>
  </>
)

export default function SettingsPage() {
  const shippingRates = useQuery({
    queryKey: queryKeys.admin.shippingRates,
    queryFn: getShippingRates,
    staleTime: 0,
  })
  const taxRates = useQuery({
    queryKey: queryKeys.admin.taxRates,
    queryFn: getTaxRates,
    staleTime: 0,
  })
  const canDeliver = shippingRates.data?.some(({ is_active }) => is_active) ?? true

  return (
    <AdminPage title="Settings">
      <div className="card-stack">
        <RateSection
          title="Shipping"
          item="shipping rate"
          hint={
            !canDeliver && (
              <p className="admin-problem" role="alert">
                No shipping rate is on, so nobody can order.
              </p>
            )
          }
          emptyMessage="No shipping rates yet"
          query={shippingRates}
          save={saveShippingRate}
          remove={deleteShippingRate}
          getName={(rate) => rate.name}
          renderRate={renderShippingRate}
          Form={ShippingRateForm}
        />
        <RateSection
          title="Tax"
          item="tax rate"
          hint={<p className="admin-muted">Check these with a tax adviser or the tax office.</p>}
          emptyMessage="No tax is added"
          query={taxRates}
          save={saveTaxRate}
          remove={deleteTaxRate}
          getName={(rate) => `the tax rate for ${getTaxPlace(rate)}`}
          renderRate={renderTaxRate}
          Form={TaxRateForm}
        />
      </div>
    </AdminPage>
  )
}
