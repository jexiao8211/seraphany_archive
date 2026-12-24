import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import ImageGallery from '../components/ImageGallery'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import PageTitle from '../components/PageTitle'
import RelatedProducts from '../components/RelatedProducts'
import { useCart } from '../contexts/CartContext'
import { useToast } from '../contexts/ToastContext'
import { useProduct } from '../hooks/useProduct'
import { formatPrice } from '../utils/format'

/** From this many down, the page says how many are left. */
const LOW_STOCK = 3

export default function ProductDetailPage() {
  const { items, addItem } = useCart()
  const { showSuccess } = useToast()
  const { data: product, isLoading, error } = useProduct()

  if (isLoading) return <Loading message="Loading product details..." />
  if (!product) {
    return (
      <LoadError item="product" error={error} backTo="/products" backLabel="Back to Products" />
    )
  }

  const { stock } = product
  const inCart = items.find((item) => item.id === product.id)?.quantity ?? 0

  const handleAddToCart = (event: MouseEvent) => {
    if (event.detail > 1) return // the second half of a double click
    addItem({
      id: product.id,
      name: product.name,
      price: product.price,
      image: product.images[0],
    })
    showSuccess('Added to cart!')
  }

  const renderBuying = () => {
    if (!product.is_available) return <p>This piece is no longer in the shop.</p>
    return (
      <>
        {stock > 0 && stock <= LOW_STOCK && <p>Only {stock} left</p>}
        <button onClick={handleAddToCart} disabled={inCart >= stock} className="add-to-cart-btn">
          {stock === 0 ? 'Sold out' : inCart >= stock ? 'In your cart' : 'Add to cart'}
        </button>
        {stock > 0 && <p className="product-detail-note">Shipping is worked out at checkout.</p>}
      </>
    )
  }

  return (
    <div className="product-detail">
      <PageTitle>{product.name}</PageTitle>
      <div className="product-detail-main">
        <ImageGallery key={product.id} product={product} />

        <div className="product-detail-info">
          <Link
            to={`/products?category=${encodeURIComponent(product.category)}`}
            className="product-detail-category"
          >
            {product.category}
          </Link>
          <h1>{product.name}</h1>
          <div className="product-detail-price">{formatPrice(product.price)}</div>
          {renderBuying()}
          {inCart > 0 && (
            <Link to="/cart" className="button secondary block">
              View cart
            </Link>
          )}
          <p className="product-detail-description">{product.description}</p>
        </div>
      </div>

      <RelatedProducts currentProduct={product} />
    </div>
  )
}
