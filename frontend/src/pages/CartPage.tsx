import { useRef } from 'react'
import { Link } from 'react-router-dom'
import HeldOrderLink from '../components/HeldOrderLink'
import OrderSummary from '../components/OrderSummary'
import PageTitle from '../components/PageTitle'
import { useCart } from '../contexts/CartContext'
import { useQuote } from '../hooks/useQuote'
import type { CartLine } from '../utils/cart'
import { getCartLines, getSubtotal } from '../utils/cart'
import { getErrorMessage } from '../utils/errors'
import { formatPrice } from '../utils/format'
import { getThumbnailUrl } from '../utils/images'

interface CartRowProps {
  line: CartLine
  onQuantity: (quantity: number) => void
  onRemove: () => void
}

function CartRow({ line, onQuantity, onRemove }: CartRowProps) {
  const { id, name, image, price, oldPrice, quantity, available, problem } = line
  const isSoldOut = available === 0
  const quantityRef = useRef<HTMLDivElement>(null)

  const handleChangeTo = (left: number) => {
    quantityRef.current?.focus() // the button that had the focus is about to go
    onQuantity(left)
  }

  return (
    <li className="cart-item">
      <img src={getThumbnailUrl(image)} alt={name} className="cart-item-image" />
      <div className="cart-item-details">
        <h2 className="cart-item-name">
          <Link to={`/products/${id}`}>{name}</Link>
        </h2>
        <p className="cart-item-price">
          {formatPrice(price)}
          {oldPrice !== undefined && ` (was ${formatPrice(oldPrice)})`}
        </p>
        <div role="status">
          {problem && <p className="cart-item-problem">{problem}</p>}
          {problem && !!available && (
            <button onClick={() => handleChangeTo(available)} className="text-link">
              Change to {available}
            </button>
          )}
          {isSoldOut && <HeldOrderLink productId={id} />}
        </div>
      </div>
      {!isSoldOut && (
        <div
          className="cart-item-quantity"
          role="group"
          aria-label={`Quantity of ${name}`}
          ref={quantityRef}
          tabIndex={-1}
        >
          <button
            onClick={() => onQuantity(quantity - 1)}
            disabled={quantity <= 1}
            className="cart-item-quantity-btn"
            aria-label={`One fewer ${name}`}
          >
            −
          </button>
          <span className="cart-item-quantity-value" aria-live="polite">
            {quantity}
          </span>
          <button
            onClick={() => onQuantity(quantity + 1)}
            disabled={available !== undefined && quantity >= available}
            className="cart-item-quantity-btn"
            aria-label={`One more ${name}`}
          >
            +
          </button>
        </div>
      )}
      <div className="cart-item-actions">
        {!isSoldOut && <p className="cart-item-total">{formatPrice(price * quantity)}</p>}
        <button onClick={onRemove} className="text-link" aria-label={`Remove ${name}`}>
          Remove
        </button>
      </div>
    </li>
  )
}

export default function CartPage() {
  const { items, removeItem, updateQuantity } = useCart()
  const { data: quote, error, refetch, isFetching } = useQuote()
  const titleRef = useRef<HTMLHeadingElement>(null)

  const lines = getCartLines(items, quote)
  const subtotal = getSubtotal(lines)
  const hasProblem = lines.some((line) => line.problem)

  const handleRemove = (id: number) => {
    titleRef.current?.focus() // the button that had the focus is about to go
    removeItem(id)
  }

  const renderCart = () => (
    <div className="cart-layout">
      <ul className="cart-items">
        {lines.map((line) => (
          <CartRow
            key={line.id}
            line={line}
            onQuantity={(quantity) => updateQuantity(line.id, quantity)}
            onRemove={() => handleRemove(line.id)}
          />
        ))}
      </ul>

      <section className="cart-summary" aria-label="Order summary">
        <OrderSummary
          subtotal={subtotal}
          shipping_amount={null}
          tax_amount={null}
          total_amount={subtotal}
        />
        {error && (
          <p role="status">
            {getErrorMessage(error, 'We could not check the latest prices.')}{' '}
            <button onClick={() => refetch()} disabled={isFetching} className="text-link">
              Try again
            </button>
          </p>
        )}
        {hasProblem ? (
          <>
            <button className="button primary block" disabled aria-describedby="cart-blocked">
              Check out
            </button>
            <p id="cart-blocked" className="form-hint">
              First change or remove what can’t be ordered.
            </p>
          </>
        ) : (
          <Link to="/checkout" className="button primary block">
            Check out
          </Link>
        )}
      </section>
    </div>
  )

  return (
    <div className="cart-page">
      <PageTitle>Your cart</PageTitle>
      <h1 className="cart-title" ref={titleRef} tabIndex={-1}>
        Your cart
      </h1>
      {items.length > 0 ? (
        renderCart()
      ) : (
        <div className="empty-state">
          <p>Your cart is empty</p>
          <Link to="/products" className="button primary">
            Go to the shop
          </Link>
        </div>
      )}
    </div>
  )
}
