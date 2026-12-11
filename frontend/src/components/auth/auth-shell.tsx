
import { Image } from '@/components/ui/image'
import { Link } from '@/lib/router'
import { AnimatePresence, motion, useReducedMotion } from 'motion/react'
import { useEffect, useState } from 'react'
import { Logo } from '@/components/layout/logo'
import { easeOut } from '@/components/motion/reveal'

const captions = [
  'One account for every department.',
  'Addresses saved once, used everywhere.',
  'Sign out here, signed out for real.',
]

export function AuthShell({
  eyebrow,
  title,
  description,
  children,
  footer,
}: {
  eyebrow: string
  title: string
  description: string
  children: React.ReactNode
  footer?: React.ReactNode
}) {
  const reduce = useReducedMotion()
  const [captionIndex, setCaptionIndex] = useState(0)

  useEffect(() => {
    if (reduce) return
    const id = window.setInterval(() => setCaptionIndex((index) => (index + 1) % captions.length), 4200)
    return () => window.clearInterval(id)
  }, [reduce])

  return (
    <div className="grid min-h-dvh lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)]">
      <div className="flex flex-col px-5 py-6 sm:px-10 lg:px-16">
        <header className="flex items-center justify-between">
          <Logo />
          <Link href="/" className="text-sm text-muted-foreground transition-colors hover:text-foreground">
            Back to store
          </Link>
        </header>

        <main id="main" className="flex flex-1 items-center py-12">
          <motion.div
            initial={reduce ? false : { opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.7, ease: easeOut }}
            className="mx-auto flex w-full max-w-md flex-col gap-8"
          >
            <div className="flex flex-col gap-3">
              <p className="font-mono text-xs tracking-widest text-muted-foreground uppercase">{eyebrow}</p>
              <h1 className="text-4xl font-semibold tracking-tight text-balance text-foreground md:text-5xl">{title}</h1>
              <p className="leading-relaxed text-pretty text-muted-foreground">{description}</p>
            </div>
            {children}
            {footer && <div className="text-sm text-muted-foreground">{footer}</div>}
          </motion.div>
        </main>

        <footer className="flex flex-wrap gap-x-5 gap-y-2 text-xs text-muted-foreground">
          <Link href="/terms" className="hover:text-foreground">
            Terms
          </Link>
          <Link href="/privacy" className="hover:text-foreground">
            Privacy
          </Link>
          <Link href="/help" className="hover:text-foreground">
            Help
          </Link>
        </footer>
      </div>

      <aside aria-hidden="true" className="relative hidden p-3 lg:sticky lg:top-0 lg:block lg:h-dvh">
        <div className="relative h-full overflow-hidden rounded-[28px] bg-muted">
          <Image src="/images/auth.png" alt="" fill priority sizes="50vw" className="animate-slow-zoom object-cover" />
          <div className="absolute inset-x-6 bottom-6 flex flex-col gap-4 rounded-2xl bg-card/80 p-6 backdrop-blur-xl">
            <div className="h-14 overflow-hidden">
              <AnimatePresence mode="wait">
                <motion.p
                  key={captionIndex}
                  initial={{ y: 28, opacity: 0 }}
                  animate={{ y: 0, opacity: 1 }}
                  exit={{ y: -28, opacity: 0 }}
                  transition={{ duration: 0.5, ease: easeOut }}
                  className="text-2xl leading-tight font-medium tracking-tight text-balance text-foreground"
                >
                  {captions[captionIndex]}
                </motion.p>
              </AnimatePresence>
            </div>
            <div className="flex gap-1.5">
              {captions.map((caption, index) => (
                <span key={caption} className="h-1 flex-1 overflow-hidden rounded-full bg-foreground/10">
                  <span
                    className={`block h-full rounded-full bg-primary transition-[width] ease-linear ${
                      index === captionIndex ? 'w-full duration-[4200ms]' : index < captionIndex ? 'w-full duration-0' : 'w-0 duration-0'
                    }`}
                  />
                </span>
              ))}
            </div>
          </div>
        </div>
      </aside>
    </div>
  )
}
