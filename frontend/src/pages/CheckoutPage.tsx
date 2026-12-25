import { useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AddressFields from '../components/AddressFields'
import DeliveryOptions from '../components/DeliveryOptions'
import { FormError } from '../components/FormMessage'
import ItemList from '../components/ItemList'
import Loading from '../components/Loading'
import OrderSummary from '../components/OrderSummary'
import PageTitle from '../components/PageTitle'
import RetryError from '../components/RetryError'
import { useAuth } from '../contexts/AuthContext'
import { useCart } from '../contexts/CartContext'
import { useDebouncedValue } from '../hooks/useDebouncedValue'
import { useOrders } from '../hooks/useOrder'
import { useQuote } from '../hooks/useQuote'
import { useRefreshOrders } from '../hooks/useRefreshOrders'
import { useShopConfig } from '../hooks/useShopConfig'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { createOrder, startPayment } from '../services/api'
import type { NewOrder, ShippingAddress } from '../types'
import { findAddressErrors, getInitialAddress } from '../utils/address'
import { getCartLines, getSubtotal } from '../utils/cart'
import { getErrorMessage, isRefused } from '../utils/errors'
import { formatPrice, getCountryName } from '../utils/format'

interface CheckoutFormProps {
  initialAddress: ShippingAddress
  onAddressChange: (address: ShippingAddress) => void
  countries: string[]
}

function CheckoutForm({ initialAddress, onAddressChange, countries }: CheckoutFormProps) {
  const navigate = useNavigate()
  const refreshOrders = useRefreshOrders()
  const { items, clearCart } = useCart()
  const [address, setAddress] = useState(initialAddress)
  const [rateId, setRateId] = useState<number>()
  const [showErrors, setShowErrors] = useState(false)
  const lastAttempt = useRef({ request: '', key: '' })

  const priced = useDebouncedValue(address)
  const quote = useQuote({
    country: priced.country || undefined,
    state: priced.state.trim(),
    shipping_rate_id: rateId,
  })
  // While this is true, the total on the screen may be for another address or an older price.
  const isUpdating =
    quote.isFetching ||
    quote.isPlaceholderData ||
    priced.country !== address.country ||
    priced.state !== address.state

  const lines = getCartLines(items, quote.data)
  const options = quote.data?.shipping_options ?? []
  const errors = showErrors ? findAddressErrors(address) : {}

  const placeOrder = useSingleMutation({
    mutationFn: async (order: NewOrder) => {
      const { id } = await createOrder(order)
      clearCart()
      // If the payment page can't be opened, the order's own page offers it again.
      const paymentUrl = await startPayment(id).catch(() => null)
      return { id, paymentUrl }
    },
    onSuccess: ({ id, paymentUrl }) => {
      // First, so that Back from the payment page leads to the order and not to an empty checkout.
      navigate(`/orders/${id}`, { replace: true })
      if (paymentUrl) window.location.assign(paymentUrl)
      else refreshOrders()
    },
    // After no answer at all the order may exist and hold the items, which a new quote would call
    // sold out. The same request again returns that order, so leave everything as it is.
    onError: (error) => isRefused(error) && quote.refetch(),
  })

  const forgetError = () => {
    if (placeOrder.isError) placeOrder.reset()
  }

  /** The same key for the same request, so that trying again can't order twice. */
  const getCheckoutKey = (order: Omit<NewOrder, 'checkout_key'>) => {
    const request = JSON.stringify(order)
    if (lastAttempt.current.request !== request) {
      lastAttempt.current = { request, key: crypto.randomUUID() }
    }
    return lastAttempt.current.key
  }

  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setShowErrors(true)
    const invalid = Object.keys(findAddressErrors(address))
    if (invalid.length > 0) {
      const fields = Array.from(event.currentTarget.elements) as HTMLInputElement[]
      fields.find((field) => invalid.includes(field.name))?.focus()
      return
    }
    if (!quote.data || quote.data.shipping_rate_id === null || isUpdating || placeOrder.isPending) {
      return
    }
    const order = {
      items: items.map((item) => ({ product_id: item.id, quantity: item.quantity })),
      shipping_address: address,
      shipping_rate_id: quote.data.shipping_rate_id,
      expected_total: quote.data.total,
    }
    placeOrder.mutate({ ...order, checkout_key: getCheckoutKey(order) })
  }

  const renderObstacle = () => {
    if (isUpdating) return null
    if (quote.error) {
      return (
        <>
          {getErrorMessage(quote.error, 'We could not work out the total.')}{' '}
          <button type="button" onClick={() => quote.refetch()} className="text-link">
            Try again
          </button>
        </>
      )
    }
    if (lines.some((line) => line.problem)) {
      return (
        <>
          Some of your items can’t be ordered.{' '}
          <Link to="/cart" className="text-link">
            Change your cart
          </Link>
        </>
      )
    }
    return address.country && options.length === 0
      ? `Sorry, we don’t deliver to ${getCountryName(address.country)}.`
      : null
  }
  const obstacle = renderObstacle()

  const getButtonText = () => {
    if (placeOrder.isPending) return 'One moment…'
    if (isUpdating) return 'Updating the total…'
    return quote.data?.shipping_rate_id ? `Pay ${formatPrice(quote.data.total)}` : 'Pay'
  }

  if (items.length === 0) {
    if (!placeOrder.isIdle) return <Loading message="Opening the payment page…" />
    return (
      <div className="empty-state">
        <h1>Your cart is empty</h1>
        <Link to="/products" className="button primary">
          Go to the shop
        </Link>
      </div>
    )
  }

  return (
    <div className="page">
      <PageTitle>Checkout</PageTitle>
      <div className="page-header">
        <h1>Checkout</h1>
        <Link to="/cart" className="text-link">
          Back to cart
        </Link>
      </div>

      <form onSubmit={handleSubmit} className="checkout-layout" noValidate>
        {/* Nothing may change while the order is on its way, or it would not match the screen. */}
        <fieldset disabled={placeOrder.isPending} className="card checkout-delivery">
          <h2 className="card-title">Delivery address</h2>
          <AddressFields
            address={address}
            errors={errors}
            countries={countries}
            onChange={(changes) => {
              const changed = { ...address, ...changes }
              setAddress(changed)
              onAddressChange(changed)
              forgetError()
            }}
          />
          {options.length > 0 && (
            <DeliveryOptions
              options={options}
              selectedId={
                options.find((option) => option.id === rateId)?.id ??
                quote.data?.shipping_rate_id ??
                null
              }
              onSelect={(id) => {
                setRateId(id)
                forgetError()
              }}
            />
          )}
        </fieldset>

        <section className="card checkout-summary">
          <h2 className="card-title">Your order</h2>
          <ItemList items={lines} />
          <OrderSummary
            subtotal={quote.data?.subtotal ?? getSubtotal(lines)}
            shipping_amount={quote.data?.shipping_amount ?? null}
            tax_amount={quote.data?.tax_amount ?? null}
            total_amount={quote.data?.total ?? getSubtotal(lines)}
            unknownText="–"
          />
          <div role="status">{obstacle && <p className="form-error">{obstacle}</p>}</div>
          <FormError error={placeOrder.error} fallback="Something went wrong. Please try again." />
          <button
            type="submit"
            disabled={isUpdating || placeOrder.isPending || obstacle !== null}
            className="button primary block"
          >
            {getButtonText()}
          </button>
        </section>
      </form>
    </div>
  )
}

export default function CheckoutPage() {
  const { user } = useAuth()
  const { typedAddress, setTypedAddress } = useCart()
  const config = useShopConfig()
  const orders = useOrders()

  if (config.isPending || orders.isPending) return <Loading />
  if (!config.data) {
    return (
      <RetryError
        title="Could not open the checkout"
        query={config}
        message="Your cart is kept. Please try again in a moment."
      />
    )
  }

  const { payments, countries } = config.data
  if (payments === 'off' || countries.length === 0) {
    return (
      <div className="empty-state">
        <h1>We are not taking orders right now</h1>
        <p>Your cart is kept, so you can finish later.</p>
        <Link to="/cart" className="button primary">
          Back to cart
        </Link>
      </div>
    )
  }

  const lastAddress = orders.data?.items[0]?.shipping_address
  // Never what someone else typed on this browser.
  const typed = typedAddress?.userId === user?.id ? typedAddress?.address : undefined
  return (
    <CheckoutForm
      initialAddress={typed ?? getInitialAddress(user, lastAddress, countries)}
      onAddressChange={(address) => setTypedAddress({ userId: user?.id, address })}
      countries={countries}
    />
  )
}
