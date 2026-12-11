import { cn } from '@/lib/utils'

interface ImageProps extends Omit<React.ImgHTMLAttributes<HTMLImageElement>, 'src' | 'alt'> {
  src: string
  alt: string
  /** Fill the nearest positioned parent (same idea as next/image `fill`). */
  fill?: boolean
  /** Load immediately for above-the-fold images. */
  priority?: boolean
}

/** Plain <img> with the small subset of next/image props this project uses. */
export function Image({ fill, priority, className, sizes, ...props }: ImageProps) {
  return (
    <img
      {...props}
      sizes={sizes}
      loading={priority ? 'eager' : 'lazy'}
      decoding="async"
      fetchPriority={priority ? 'high' : undefined}
      className={cn(fill && 'absolute inset-0 size-full', className)}
    />
  )
}
