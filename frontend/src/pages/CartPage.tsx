import { Link } from 'react-router-dom'
import OrderSummary from '../components/OrderSummary'
import { useCart } from '../contexts/CartContext'
import { formatPrice } from '../utils/format'
import { getImageUrl } from '../utils/images'

export default function CartPage() {
  const { items, total, removeItem, updateQuantity } = useCart()

  if (items.length === 0) {
    return (
      <div className="cart-page">
        <h1 className="cart-title">Shopping Cart</h1>
        <div className="empty-state">
          <p>Your cart is empty</p>
          <Link to="/products" className="button primary">
            Continue Shopping
          </Link>
        </div>
      </div>
    )
  }

  return (
    <div className="cart-page">
      <h1 className="cart-title">Shopping Cart</h1>

      <div className="cart-layout">
        <div className="cart-items">
          {items.map((item) => (
            <div key={item.id} className="cart-item">
              <img src={getImageUrl(item.image)} alt={item.name} className="cart-item-image" />
              <div className="cart-item-details">
                <h2 className="cart-item-name">{item.name}</h2>
                <p className="cart-item-price">{formatPrice(item.price)}</p>
              </div>
              <div className="cart-item-quantity">
                <button
                  onClick={() => updateQuantity(item.id, item.quantity - 1)}
                  className="cart-item-quantity-btn"
                  aria-label={`One fewer ${item.name}`}
                >
                  -
                </button>
                <span className="cart-item-quantity-value">{item.quantity}</span>
                <button
                  onClick={() => updateQuantity(item.id, item.quantity + 1)}
                  className="cart-item-quantity-btn"
                  aria-label={`One more ${item.name}`}
                >
                  +
                </button>
              </div>
              <div className="cart-item-actions">
                <p className="cart-item-total">{formatPrice(item.price * item.quantity)}</p>
                <button onClick={() => removeItem(item.id)} className="cart-item-remove">
                  Remove
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="cart-summary">
          <h2 className="cart-summary-title">Order Summary</h2>
          <OrderSummary total={total} />
          <Link to="/checkout" className="button primary block">
            Proceed to Checkout
          </Link>
          <Link to="/products" className="button secondary block">
            Continue Shopping
          </Link>
        </div>
      </div>
    </div>
  )
}
