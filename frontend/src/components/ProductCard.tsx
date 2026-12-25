import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { Product } from '../types'
import { formatPrice } from '../utils/format'
import { getThumbnailUrl } from '../utils/images'

/** A product in the shop grid. Hovering shows its second photo, if it has one. */
export default function ProductCard({ product }: { product: Product }) {
  const [isHovered, setIsHovered] = useState(false)
  const image = (isHovered && product.images[1]) || product.images[0]

  return (
    <Link
      to={`/products/${product.id}`}
      className="product-card"
      onMouseEnter={() => setIsHovered(true)}
      onMouseLeave={() => setIsHovered(false)}
    >
      <div className="product-card-image">
        <img src={getThumbnailUrl(image)} alt="" loading="lazy" />
        {product.stock === 0 && <span className="badge product-card-badge">Sold out</span>}
      </div>
      <div className="product-card-name">{product.name}</div>
      <div className="product-card-price">{formatPrice(product.price)}</div>
    </Link>
  )
}
