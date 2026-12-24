import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Product } from '../types'
import { formatPrice } from '../utils/format'
import { getImageUrl } from '../utils/images'

const MAX_RELATED = 6

/** Other products in the same category. Shows nothing while loading or if there are none. */
export default function RelatedProducts({ currentProduct }: { currentProduct: Product }) {
  // One extra, because the current product may be among the results.
  const filters = { category: currentProduct.category, limit: MAX_RELATED + 1 }
  const { data: products = [] } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
  })
  const related = products
    .filter((product) => product.id !== currentProduct.id)
    .slice(0, MAX_RELATED)

  if (related.length === 0) return null

  return (
    <section className="related-products">
      <h2 className="related-products-title">Related Products</h2>
      <div className="related-products-grid">
        {related.map((product) => (
          <Link key={product.id} to={`/products/${product.id}`} className="related-product-card">
            <div className="related-product-image">
              <img src={getImageUrl(product.images[0])} alt={product.name} loading="lazy" />
            </div>
            <div className="related-product-name">{product.name}</div>
            <div className="related-product-price">{formatPrice(product.price)}</div>
          </Link>
        ))}
      </div>
    </section>
  )
}
