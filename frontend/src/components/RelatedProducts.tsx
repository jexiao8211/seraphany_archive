import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { getProducts } from '../services/api'
import { queryKeys } from '../services/queryKeys'
import type { Product } from '../types'
import { formatPrice } from '../utils/format'
import { getThumbnailUrl } from '../utils/images'

const MAX_RELATED = 6

/** Other products to buy in the same category. Shows nothing while loading or if there are none. */
export default function RelatedProducts({ currentProduct }: { currentProduct: Product }) {
  // One extra, because the current product may be among the results.
  const filters = { category: currentProduct.category, in_stock: true, limit: MAX_RELATED + 1 }
  const { data } = useQuery({
    queryKey: queryKeys.products.list(filters),
    queryFn: () => getProducts(filters),
  })
  const related = (data?.items ?? [])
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
              <img src={getThumbnailUrl(product.images[0])} alt="" loading="lazy" />
            </div>
            <div className="related-product-name">{product.name}</div>
            <div className="related-product-price">{formatPrice(product.price)}</div>
          </Link>
        ))}
      </div>
    </section>
  )
}
