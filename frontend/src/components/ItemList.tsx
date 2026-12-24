import { formatPrice } from '../utils/format'
import { getThumbnailUrl } from '../utils/images'

export interface ListedItem {
  id: number
  name: string
  image?: string | null
  price: number
  quantity: number
  /** Something wrong with this item, such as "Sold out". */
  problem?: string | null
}

/** What was, or is about to be, ordered. */
export default function ItemList({ items }: { items: ListedItem[] }) {
  return (
    <ul className="item-list">
      {items.map(({ id, name, image, price, quantity, problem }) => (
        <li key={id} className="item-list-row">
          <img src={getThumbnailUrl(image)} alt="" className="item-list-image" />
          <div className="item-list-details">
            <p className="item-list-name">{name}</p>
            {quantity > 1 && (
              <p>
                {quantity} × {formatPrice(price)}
              </p>
            )}
            {problem && <p className="item-list-problem">{problem}</p>}
          </div>
          <p className="item-list-total">{formatPrice(price * quantity)}</p>
        </li>
      ))}
    </ul>
  )
}
