import { useRef, useState } from 'react'
import type { UIEvent } from 'react'
import type { Product } from '../types'
import { getImageUrl } from '../utils/images'
import { ChevronLeftIcon, ChevronRightIcon } from './icons'

/**
 * A product's photos: stacked on wide screens, a swipeable row on phones. The browser does the
 * swiping (CSS scroll snap); the arrows and dots just scroll the row and are hidden when stacked.
 */
export default function ImageGallery({ product }: { product: Product }) {
  const trackRef = useRef<HTMLDivElement>(null)
  const [currentIndex, setCurrentIndex] = useState(0)

  const images = product.images.length > 0 ? product.images : [undefined]
  const lastIndex = images.length - 1

  const handleScroll = ({ currentTarget: track }: UIEvent<HTMLDivElement>) =>
    setCurrentIndex(Math.round(track.scrollLeft / track.clientWidth))

  const goTo = (index: number) => {
    const track = trackRef.current
    track?.scrollTo({ left: index * track.clientWidth, behavior: 'smooth' })
  }

  return (
    <div className="image-gallery">
      <div className="gallery-track" ref={trackRef} onScroll={handleScroll}>
        {images.map((image, index) => (
          <div key={image ?? 'placeholder'} className="gallery-slide">
            <img
              src={getImageUrl(image)}
              alt={`${product.name} - Image ${index + 1}`}
              loading={index === 0 ? 'eager' : 'lazy'}
            />
          </div>
        ))}
      </div>

      {images.length > 1 && (
        <div className="gallery-controls">
          <button
            className="gallery-arrow left"
            onClick={() => goTo(currentIndex === 0 ? lastIndex : currentIndex - 1)}
            aria-label="Previous image"
          >
            <ChevronLeftIcon />
          </button>
          <button
            className="gallery-arrow right"
            onClick={() => goTo(currentIndex === lastIndex ? 0 : currentIndex + 1)}
            aria-label="Next image"
          >
            <ChevronRightIcon />
          </button>
          <div className="gallery-dots">
            {images.map((image, index) => (
              <button
                key={image}
                className={`gallery-dot ${index === currentIndex ? 'active' : ''}`}
                onClick={() => goTo(index)}
                aria-label={`Go to image ${index + 1}`}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
