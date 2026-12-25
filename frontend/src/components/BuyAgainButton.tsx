import { Link, useNavigate } from 'react-router-dom'
import { useCart } from '../contexts/CartContext'
import { useSingleMutation } from '../hooks/useSingleMutation'
import { getQuote } from '../services/api'
import type { Order } from '../types'
import { FormError } from './FormMessage'

/** Puts what is still for sale from an old order back in the cart. */
export default function BuyAgainButton({ order }: { order: Order }) {
  const navigate = useNavigate()
  const { items, addItem, updateQuantity } = useCart()

  const buyAgain = useSingleMutation({
    mutationFn: () =>
      getQuote({
        items: order.items.map(({ product_id, quantity }) => ({ product_id, quantity })),
      }),
    onSuccess: ({ lines }) => {
      const forSale = lines.filter(({ available }) => available > 0)
      for (const { product_id: id, name, price, image, quantity, available } of forSale) {
        addItem({ id, name: name ?? '', price, image: image ?? undefined })
        // What is in the cart already was chosen later than the old order.
        const inCart = items.find((item) => item.id === id)?.quantity ?? 0
        updateQuantity(id, Math.max(inCart, Math.min(quantity, available)))
      }
      if (forSale.length === lines.length) navigate('/cart')
    },
  })

  const soldNames = order.items
    .filter(({ product_id }) =>
      buyAgain.data?.lines.some((line) => line.product_id === product_id && line.available === 0)
    )
    .map((item) => item.product_name)
  const hasRest = !!buyAgain.data && soldNames.length < order.items.length

  return (
    <div>
      <FormError error={buyAgain.error} fallback="Could not reach the shop. Please try again." />
      {soldNames.length === 0 && (
        <button
          onClick={() => buyAgain.mutate()}
          disabled={buyAgain.isPending || buyAgain.isSuccess}
          className="button primary"
        >
          Buy again
        </button>
      )}
      {soldNames.length > 0 && (
        <p role="status">
          No longer for sale: {soldNames.join(', ')}.{' '}
          {hasRest && (
            <>
              The rest is in <Link to="/cart">your cart</Link>.
            </>
          )}
        </p>
      )}
    </div>
  )
}
