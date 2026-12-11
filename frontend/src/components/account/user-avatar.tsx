import { useState } from 'react'
import { initials } from '@/lib/navigation'
import { cn } from '@/lib/utils'
import type { User } from '@/types/auth'

/** Profile picture, or the user's initials when there is none (or the image fails to load). */
export function UserAvatar({
  user,
  src,
  className,
  textClassName = 'text-xl',
}: {
  user: Pick<User, 'first_name' | 'last_name' | 'email' | 'phone' | 'avatar_url'>
  /** Override the image, e.g. a local preview of a file the user just picked. */
  src?: string | null
  className?: string
  textClassName?: string
}) {
  const url = src === undefined ? user.avatar_url : src
  const [failed, setFailed] = useState<string | null>(null)
  const showImage = Boolean(url) && failed !== url

  return (
    <span className={cn('relative flex shrink-0 items-center justify-center overflow-hidden bg-primary font-semibold text-primary-foreground', className)}>
      {showImage ? (
        <img src={url!} alt="" onError={() => setFailed(url)} className="size-full object-cover" />
      ) : (
        <span className={textClassName} aria-hidden="true">
          {initials(user)}
        </span>
      )}
    </span>
  )
}
