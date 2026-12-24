import { useRef, useState } from 'react'
import type { ChangeEvent, Dispatch, DragEvent, SetStateAction } from 'react'
import { flushSync } from 'react-dom'
import { IMAGE_TYPES, MAX_FILE_SIZE_MB, MAX_IMAGES_PER_PRODUCT } from '../config/constants'
import { uploadProductImages } from '../services/api'
import { getErrorMessage } from '../utils/errors'
import { getThumbnailUrl } from '../utils/images'
import { ChevronLeftIcon, ChevronRightIcon } from './icons'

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
  const inputRef = useRef<HTMLInputElement>(null)
  const [problems, setProblems] = useState<string[]>([])
  const [isDraggingFile, setIsDraggingFile] = useState(false)
  const [draggedIndex, setDraggedIndex] = useState<number | null>(null)
  const [dropIndex, setDropIndex] = useState<number | null>(null)

  const upload = async (files: File[]) => {
    if (files.length === 0 || isUploading) return

    const found = files.map(findProblem).filter((problem) => problem !== null)
    const valid = files.filter((file) => findProblem(file) === null)
    if (images.length + valid.length > MAX_IMAGES_PER_PRODUCT) {
      setProblems([`A product can have at most ${MAX_IMAGES_PER_PRODUCT} photos.`])
      return
    }

    setProblems([])
    if (valid.length > 0) {
      setIsUploading(true)
      try {
        const result = await uploadProductImages(valid)
        setImages((current) => [...current, ...result.uploaded_paths])
        found.push(...result.errors)
      } catch (error) {
        found.push(getErrorMessage(error, 'Upload failed. Please try again.'))
      } finally {
        setIsUploading(false)
      }
    }
    setProblems(found)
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

  const movePhoto = (from: number, to: number) =>
    setImages((current) => {
      const reordered = [...current]
      const [moved] = reordered.splice(from, 1)
      reordered.splice(to, 0, moved)
      return reordered
    })

  const handleMoveClick = (button: HTMLButtonElement, from: number, to: number) => {
    if (to < 0 || to >= images.length) return
    // The browser drops the focus when an element moves. Put it back, to allow pressing again.
    flushSync(() => movePhoto(from, to))
    button.focus()
  }

  const handleRemove = (index: number) => {
    setImages((current) => current.filter((_, i) => i !== index))
    inputRef.current?.focus()
  }

  const endReorder = () => {
    setDraggedIndex(null)
    setDropIndex(null)
  }

  const handleReorderDrop = (event: DragEvent, targetIndex: number) => {
    event.preventDefault()
    if (draggedIndex !== null) movePhoto(draggedIndex, targetIndex)
    endReorder()
  }

  return (
    <fieldset className="image-upload">
      <legend className="form-label">Photos</legend>

      {images.length > 0 && (
        <>
          <p className="form-hint">The first one is the main photo.</p>
          <ul className="image-preview-grid">
            {images.map((image, index) => (
              <li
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
                <img src={getThumbnailUrl(image)} alt={`Photo ${index + 1}`} draggable={false} />
                <div className="image-preview-actions">
                  <button
                    type="button"
                    onClick={(event) => handleMoveClick(event.currentTarget, index, index - 1)}
                    aria-disabled={index === 0}
                    aria-label={`Move photo ${index + 1} left`}
                  >
                    <ChevronLeftIcon />
                  </button>
                  <button
                    type="button"
                    onClick={(event) => handleMoveClick(event.currentTarget, index, index + 1)}
                    aria-disabled={index === images.length - 1}
                    aria-label={`Move photo ${index + 1} right`}
                  >
                    <ChevronRightIcon />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleRemove(index)}
                    aria-label={`Remove photo ${index + 1}`}
                  >
                    ×
                  </button>
                </div>
              </li>
            ))}
          </ul>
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
          ref={inputRef}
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
              Drop photos here, or <span className="upload-link">choose files</span>
            </>
          )}
        </span>
        <span className="form-hint">JPG, PNG or WebP, up to {MAX_FILE_SIZE_MB} MB each</span>
      </label>

      {problems.length > 0 && (
        <ul className="form-error upload-problems" role="alert">
          {problems.map((problem) => (
            <li key={problem}>{problem}</li>
          ))}
        </ul>
      )}
    </fieldset>
  )
}
