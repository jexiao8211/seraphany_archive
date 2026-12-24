import ImageGallery from '../components/ImageGallery'
import Loading from '../components/Loading'
import LoadError from '../components/LoadError'
import RelatedProducts from '../components/RelatedProducts'
import { useCart } from '../contexts/CartContext'
import { useToast } from '../contexts/ToastContext'
import { useProduct } from '../hooks/useProduct'
import { formatPrice } from '../utils/format'

export default function ProductDetailPage() {
  const { addItem } = useCart()
  const { showSuccess } = useToast()
  const { data: product, isLoading, error } = useProduct()

  if (isLoading) return <Loading message="Loading product details..." />
  if (!product) {
    return (
      <LoadError item="product" error={error} backTo="/products" backLabel="Back to Products" />
    )
  }

  const handleAddToCart = () => {
    addItem({
      id: product.id,
      name: product.name,
      price: product.price,
      image: product.images[0],
    })
    showSuccess('Added to cart!')
  }

  return (
    <div className="product-detail">
      <div className="product-detail-main">
        <ImageGallery key={product.id} product={product} />

        <div className="product-detail-info">
          <div className="product-detail-category">{product.category}</div>
          <h1>{product.name}</h1>
          <div className="product-detail-price">{formatPrice(product.price)}</div>
          <p>Free shipping. Tax included.</p>
          <button
            onClick={handleAddToCart}
            disabled={!product.is_available}
            className="add-to-cart-btn"
          >
            {product.is_available ? 'Add to cart' : 'Sold out'}
          </button>
          <p className="product-detail-description">{product.description}</p>
        </div>
      </div>

      <RelatedProducts currentProduct={product} />
    </div>
  )
}
