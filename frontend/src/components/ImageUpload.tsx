import { useState } from 'react'
import type { ChangeEvent, Dispatch, DragEvent, SetStateAction } from 'react'
import { IMAGE_TYPES, MAX_FILE_SIZE_MB, MAX_IMAGES_PER_PRODUCT } from '../config/constants'
import { useToast } from '../contexts/ToastContext'
import { uploadProductImages } from '../services/api'
import { getErrorMessage } from '../utils/errors'
import { getImageUrl } from '../utils/images'

interface ImageUploadProps {
  images: string[]
  setImages: Dispatch<SetStateAction<string[]>>
  isUploading: boolean
  setIsUploading: (isUploading: boolean) => void
}

function findProblem(file: File): string | null {
  if (!IMAGE_TYPES.includes(file.type)) return `${file.name} is not a JPG, PNG or WebP image.`
  if (file.size > MAX_FILE_SIZE_MB * 1024 * 1024) {
    return `${file.name} is larger than ${MAX_FILE_SIZE_MB} MB.`
  }
  return null
}

/** Uploads photos as soon as they are picked or dropped, and lets them be reordered and removed. */
export default function ImageUpload({
  images,
  setImages,
  isUploading,
  setIsUploading,
}: ImageUploadProps) {
  const { showError, showWarning } = useToast()
  const [isDraggingFile, setIsDraggingFile] = useState(false)
  const [draggedIndex, setDraggedIndex] = useState<number | null>(null)
  const [dropIndex, setDropIndex] = useState<number | null>(null)

  const upload = async (files: File[]) => {
    if (files.length === 0 || isUploading) return

    const problems = files.map(findProblem).filter((problem) => problem !== null)
    const valid = files.filter((file) => findProblem(file) === null)
    if (images.length + valid.length > MAX_IMAGES_PER_PRODUCT) {
      showError(`A product can have at most ${MAX_IMAGES_PER_PRODUCT} images.`)
      return
    }

    if (valid.length > 0) {
      setIsUploading(true)
      try {
        const result = await uploadProductImages(valid)
        setImages((current) => [...current, ...result.uploaded_paths])
        problems.push(...result.errors)
      } catch (error) {
        showError(getErrorMessage(error, 'Upload failed. Please try again.'))
      } finally {
        setIsUploading(false)
      }
    }
    if (problems.length > 0) showWarning(problems.join(' '))
  }

  const handlePick = (event: ChangeEvent<HTMLInputElement>) => {
    upload(Array.from(event.target.files ?? []))
    event.target.value = '' // so that picking the same file again still counts as a change
  }

  const handleFileDrop = (event: DragEvent) => {
    event.preventDefault()
    setIsDraggingFile(false)
    upload(Array.from(event.dataTransfer.files))
  }

  const endReorder = () => {
    setDraggedIndex(null)
    setDropIndex(null)
  }

  const handleReorderDrop = (event: DragEvent, targetIndex: number) => {
    event.preventDefault()
    if (draggedIndex !== null) {
      setImages((current) => {
        const reordered = [...current]
        const [moved] = reordered.splice(draggedIndex, 1)
        reordered.splice(targetIndex, 0, moved)
        return reordered
      })
    }
    endReorder()
  }

  return (
    <fieldset className="image-upload">
      <legend className="form-label">Product Images</legend>

      {images.length > 0 && (
        <>
          <p className="form-hint">Drag to reorder. The first image is the main one.</p>
          <div className="image-preview-grid">
            {images.map((image, index) => (
              <div
                key={image}
                className={[
                  'image-preview',
                  index === draggedIndex && 'dragging',
                  index === dropIndex && 'drop-target',
                ]
                  .filter(Boolean)
                  .join(' ')}
                draggable
                onDragStart={() => setDraggedIndex(index)}
                onDragOver={(event) => {
                  event.preventDefault()
                  if (draggedIndex !== null && draggedIndex !== index) setDropIndex(index)
                }}
                onDragLeave={() => setDropIndex(null)}
                onDrop={(event) => handleReorderDrop(event, index)}
                onDragEnd={endReorder}
              >
                <img src={getImageUrl(image)} alt={`Product ${index + 1}`} draggable={false} />
                <button
                  type="button"
                  onClick={() => setImages((current) => current.filter((_, i) => i !== index))}
                  className="remove-image-btn"
                  aria-label={`Remove image ${index + 1}`}
                >
                  ×
                </button>
              </div>
            ))}
          </div>
        </>
      )}

      <label
        className={`upload-area ${isDraggingFile ? 'drag-active' : ''}`}
        onDragOver={(event) => {
          event.preventDefault()
          setIsDraggingFile(true)
        }}
        onDragLeave={() => setIsDraggingFile(false)}
        onDrop={handleFileDrop}
      >
        <input
          type="file"
          multiple
          accept={IMAGE_TYPES.join(',')}
          onChange={handlePick}
          disabled={isUploading}
          className="visually-hidden"
        />
        <span>
          {isUploading ? (
            'Uploading...'
          ) : (
            <>
              Drag images here, or <span className="upload-link">browse files</span>
            </>
          )}
        </span>
        <span className="form-hint">JPG, PNG or WebP, up to {MAX_FILE_SIZE_MB} MB each</span>
      </label>
    </fieldset>
  )
}
