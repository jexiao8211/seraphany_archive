import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import AdminList from '../../components/admin/AdminList'
import AdminPage from '../../components/admin/AdminPage'
import FilterTabs from '../../components/admin/FilterTabs'
import SearchField from '../../components/admin/SearchField'
import { useAdminMutation } from '../../components/admin/useAdminMutation'
import { useListParams } from '../../components/admin/useListParams'
import { CATEGORIES } from '../../config/constants'
import { useToast } from '../../contexts/ToastContext'
import { deleteProduct, getAdminProducts, getCategories, updateProduct } from '../../services/api'
import { queryKeys } from '../../services/queryKeys'
import type { Product } from '../../types'
import { getErrorMessage } from '../../utils/errors'
import { capitalize, formatPrice } from '../../utils/format'
import { getThumbnailUrl } from '../../utils/images'

const TABS = [
  { value: 'shop', label: 'In the shop' },
  { value: 'removed', label: 'Removed' },
]

export default function ProductsPage() {
  const { showSuccess, showError } = useToast()
  const { get, page, setFilter, setPage } = useListParams()
  const search = get('search')
  const category = get('category')
  const isRemovedTab = get('show') === 'removed'

  const filters = {
    search: search || undefined,
    category: category || undefined,
    removed: isRemovedTab || undefined,
    page,
  }
  const products = useQuery({
    queryKey: queryKeys.admin.products(filters),
    queryFn: () => getAdminProducts(filters),
    placeholderData: keepPreviousData,
    staleTime: 0,
  })

  // The usual categories, plus any other that is in use.
  const { data: usedCategories = [] } = useQuery({
    queryKey: queryKeys.products.categories,
    queryFn: getCategories,
  })
  const categories = [...new Set([...CATEGORIES, ...usedCategories, category])]
    .filter(Boolean)
    .sort()

  const move = useAdminMutation({
    mutationFn: async (product: Product) => {
      if (product.is_available) await deleteProduct(product.id)
      else await updateProduct(product.id, { is_available: true })
    },
    changes: [queryKeys.products.all],
    onSuccess: (_, product) =>
      showSuccess(product.is_available ? 'Removed from the shop' : 'Back in the shop'),
    onError: (error) => showError(getErrorMessage(error, 'Could not change the product.')),
  })

  const handleMove = (product: Product) => {
    const question = `Remove "${product.name}" from the shop? Past orders keep it, and you can put it back.`
    if (!product.is_available || window.confirm(question)) move.mutate(product)
  }

  return (
    <AdminPage
      title="Products"
      actions={
        <Link to="/admin/products/new" className="button primary">
          Add product
        </Link>
      }
    >
      <FilterTabs label="Which products" name="show" tabs={TABS} />
      <div className="admin-controls">
        <SearchField
          label="Search products"
          value={search}
          onSearch={(text) => setFilter('search', text)}
        />
        <select
          value={category}
          onChange={(event) => setFilter('category', event.target.value)}
          aria-label="Category"
          className="form-input admin-filter"
        >
          <option value="">All categories</option>
          {categories.map((name) => (
            <option key={name} value={name}>
              {capitalize(name)}
            </option>
          ))}
        </select>
      </div>

      <AdminList
        query={products}
        items="products"
        emptyMessage={
          search || category
            ? 'No products match'
            : isRemovedTab
              ? 'Nothing has been removed'
              : 'No products yet'
        }
        onPageChange={setPage}
      >
        {(items) => (
          <div className="admin-table-wrapper">
            <table className="admin-table admin-products">
              <thead>
                <tr>
                  <th>
                    <span className="visually-hidden">Photo</span>
                  </th>
                  <th>Name</th>
                  <th>Price</th>
                  <th>Stock</th>
                  <th>
                    <span className="visually-hidden">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {items.map((product) => (
                  <tr key={product.id}>
                    <td>
                      <img
                        src={getThumbnailUrl(product.images[0])}
                        alt=""
                        className="admin-thumbnail"
                        loading="lazy"
                      />
                    </td>
                    <td>
                      <span className="admin-row-title">{product.name}</span>
                      <div className="admin-muted">{capitalize(product.category)}</div>
                    </td>
                    <td>{formatPrice(product.price)}</td>
                    <td>
                      {product.stock > 0 ? (
                        `${product.stock} in stock`
                      ) : (
                        <span className="badge">Sold out</span>
                      )}
                    </td>
                    <td className="admin-cell-number">
                      <div className="admin-row-actions">
                        <Link
                          to={`/admin/products/${product.id}/edit`}
                          className="text-link"
                          aria-label={`Edit ${product.name}`}
                        >
                          Edit
                        </Link>
                        <button
                          onClick={() => handleMove(product)}
                          disabled={move.isPending}
                          className="text-link"
                          aria-label={
                            product.is_available
                              ? `Remove ${product.name} from shop`
                              : `Put back ${product.name}`
                          }
                        >
                          {product.is_available ? 'Remove from shop' : 'Put back'}
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </AdminList>
    </AdminPage>
  )
}
