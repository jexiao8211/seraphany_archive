import { useMutation, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, Navigate } from 'react-router-dom'
import { TextField } from '../components/FormField'
import OrderSummary from '../components/OrderSummary'
import { useCart } from '../contexts/CartContext'
import { useToast } from '../contexts/ToastContext'
import { createOrder } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { ShippingAddress } from '../types'
import { getErrorMessage } from '../utils/errors'
import { formatPrice } from '../utils/format'
import { getImageUrl } from '../utils/images'

const ADDRESS_FIELDS: Array<{
  name: keyof ShippingAddress
  label: string
  placeholder: string
  autoComplete: string
}> = [
  {
    name: 'street',
    label: 'Street Address',
    placeholder: '123 Main Street',
    autoComplete: 'street-address',
  },
  { name: 'city', label: 'City', placeholder: 'New York', autoComplete: 'address-level2' },
  { name: 'state', label: 'State', placeholder: 'NY', autoComplete: 'address-level1' },
  { name: 'zip_code', label: 'ZIP Code', placeholder: '10001', autoComplete: 'postal-code' },
  {
    name: 'country',
    label: 'Country',
    placeholder: 'United States',
    autoComplete: 'country-name',
  },
]

const EMPTY_ADDRESS: ShippingAddress = {
  street: '',
  city: '',
  state: '',
  zip_code: '',
  country: '',
}

export default function CheckoutPage() {
  const queryClient = useQueryClient()
  const { items, total, clearCart } = useCart()
  const { showError } = useToast()
  const [address, setAddress] = useState(EMPTY_ADDRESS)
  const [showErrors, setShowErrors] = useState(false)

  const placeOrder = useMutation({
    mutationFn: createOrder,
    onSuccess: () => {
      clearCart()
      queryClient.invalidateQueries({ queryKey: queryKeys.orders.all })
    },
    onError: (error) =>
      showError(getErrorMessage(error, 'Could not place your order. Please try again.')),
  })

  const handleSubmit = (event: FormEvent) => {
    event.preventDefault()
    setShowErrors(true)
    if (ADDRESS_FIELDS.some(({ name }) => !address[name].trim())) return
    placeOrder.mutate({
      items: items.map((item) => ({ product_id: item.id, quantity: item.quantity })),
      shipping_address: address,
    })
  }

  if (placeOrder.data) {
    return <Navigate to={`/order-confirmation/${placeOrder.data.id}`} replace />
  }

  if (items.length === 0) {
    return (
      <div className="empty-state">
        <h1>Your cart is empty</h1>
        <p>Add some items to your cart before checking out.</p>
        <Link to="/products" className="button primary">
          Continue Shopping
        </Link>
      </div>
    )
  }

  return (
    <div className="page">
      <div className="page-header">
        <h1>Checkout</h1>
        <Link to="/cart" className="button secondary">
          Back to Cart
        </Link>
      </div>

      <div className="checkout-layout">
        <section className="card checkout-summary">
          <h2 className="card-title">Order Summary</h2>
          {items.map((item) => (
            <div key={item.id} className="checkout-item">
              <img src={getImageUrl(item.image)} alt={item.name} className="checkout-item-image" />
              <div className="checkout-item-details">
                <h3 className="checkout-item-name">{item.name}</h3>
                <p>{formatPrice(item.price)}</p>
                <p>Qty: {item.quantity}</p>
              </div>
              <div className="checkout-item-total">{formatPrice(item.price * item.quantity)}</div>
            </div>
          ))}
          <OrderSummary total={total} />
        </section>

        <form onSubmit={handleSubmit} className="card" noValidate>
          <h2 className="card-title">Shipping Address</h2>
          <div className="address-fields">
            {ADDRESS_FIELDS.map(({ name, label, ...inputProps }) => (
              <TextField
                key={name}
                label={`${label} *`}
                name={name}
                value={address[name]}
                onChange={(event) => setAddress({ ...address, [name]: event.target.value })}
                error={showErrors && !address[name].trim() ? `${label} is required` : undefined}
                {...inputProps}
              />
            ))}
          </div>
          <div className="form-actions">
            <button type="submit" disabled={placeOrder.isPending} className="button primary">
              {placeOrder.isPending ? 'Placing Order...' : 'Place Order'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
