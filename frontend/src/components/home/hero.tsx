
import { Image } from '@/components/ui/image'
import { Link } from '@/lib/router'
import { motion, useReducedMotion, useScroll, useTransform } from 'motion/react'
import { useRef } from 'react'
import { ArrowRight, ArrowUpRight } from 'lucide-react'
import { useAuth } from '@/context/auth-context'
import { easeOut } from '@/components/motion/reveal'

const headline = ['Everything', 'you shop,', 'one place.']

export function Hero() {
  const ref = useRef<HTMLElement>(null)
  const reduce = useReducedMotion()
  const { status } = useAuth()
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end start'] })
  const imageY = useTransform(scrollYProgress, [0, 1], ['0%', reduce ? '0%' : '12%'])

  return (
    <section ref={ref} aria-labelledby="hero-title" className="relative overflow-hidden">
      <div className="mx-auto grid max-w-7xl gap-10 px-4 pt-8 pb-16 md:px-8 lg:grid-cols-[1.15fr_1fr] lg:gap-16 lg:pt-16 lg:pb-24">
        <div className="flex flex-col justify-center gap-8">
          <motion.p
            initial={reduce ? false : { opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.6, ease: easeOut }}
            className="inline-flex w-fit items-center gap-2 rounded-full border border-border bg-card px-3 py-1.5 font-mono text-xs tracking-wider text-muted-foreground uppercase"
          >
            <span className="relative flex size-2">
              <span className="absolute inline-flex size-full animate-ping rounded-full bg-primary/60" />
              <span className="relative inline-flex size-2 rounded-full bg-primary" />
            </span>
            Early access · Accounts are open
          </motion.p>

          <h1 id="hero-title" className="text-5xl leading-[0.95] font-semibold tracking-tighter text-balance text-foreground sm:text-6xl lg:text-7xl xl:text-8xl">
            {headline.map((line, index) => (
              <span key={line} className="block overflow-hidden pb-1">
                <motion.span
                  className={index === 2 ? 'block text-primary' : 'block'}
                  initial={reduce ? false : { y: '105%' }}
                  animate={{ y: 0 }}
                  transition={{ duration: 0.9, delay: 0.1 + index * 0.1, ease: easeOut }}
                >
                  {line}
                </motion.span>
              </span>
            ))}
          </h1>

          <motion.p
            initial={reduce ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.45, ease: easeOut }}
            className="max-w-md text-lg leading-relaxed text-pretty text-muted-foreground"
          >
            Fashion, footwear, home and tech under a single SLICKO account. Save your addresses once and check out in a few taps — on web or mobile.
          </motion.p>

          <motion.div
            initial={reduce ? false : { opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.55, ease: easeOut }}
            className="flex flex-wrap items-center gap-3"
          >
            {status === 'authenticated' ? (
              <Link
                href="/account"
                className="group inline-flex h-12 items-center gap-2 rounded-full bg-primary px-6 text-sm font-medium text-primary-foreground transition-transform hover:scale-[1.02] active:scale-[0.98]"
              >
                Go to your account
                <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </Link>
            ) : (
              <Link
                href="/register"
                className="group inline-flex h-12 items-center gap-2 rounded-full bg-primary px-6 text-sm font-medium text-primary-foreground transition-transform hover:scale-[1.02] active:scale-[0.98]"
              >
                Create your account
                <ArrowRight className="size-4 transition-transform group-hover:translate-x-0.5" aria-hidden="true" />
              </Link>
            )}
            <Link
              href="/products"
              className="inline-flex h-12 items-center gap-2 rounded-full border border-border bg-card px-6 text-sm font-medium text-foreground transition-colors hover:border-foreground/30"
            >
              Browse the store
            </Link>
          </motion.div>
        </div>

        <motion.div
          initial={reduce ? false : { clipPath: 'inset(100% 0% 0% 0% round 28px)' }}
          animate={{ clipPath: 'inset(0% 0% 0% 0% round 28px)' }}
          transition={{ duration: 1.2, delay: 0.15, ease: easeOut }}
          className="relative aspect-[4/5] w-full overflow-hidden rounded-[28px] bg-muted lg:aspect-auto lg:min-h-[640px]"
        >
          <motion.div style={{ y: imageY }} className="absolute inset-0 -top-[6%] h-[112%]">
            <Image
              src="/images/hero.png"
              alt="Model wearing an oversized cobalt wool coat in a pale studio"
              fill
              priority
              sizes="(min-width: 1024px) 45vw, 100vw"
              className="animate-slow-zoom object-cover"
            />
          </motion.div>

          <motion.div
            initial={reduce ? false : { opacity: 0, y: 20 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.8, delay: 0.9, ease: easeOut }}
            className="absolute inset-x-4 bottom-4 flex items-end justify-between gap-4 rounded-2xl bg-card/80 p-4 backdrop-blur-xl sm:inset-x-5 sm:bottom-5"
          >
            <div className="flex flex-col gap-0.5">
              <span className="font-mono text-[11px] tracking-widest text-muted-foreground uppercase">Featured edit</span>
              <span className="text-base font-medium tracking-tight text-foreground">Cold-weather layers</span>
            </div>
            <Link
              href="/category/fashion"
              aria-label="Shop the cold-weather layers edit"
              className="flex size-10 shrink-0 items-center justify-center rounded-full bg-ink text-ink-foreground transition-transform hover:rotate-45"
            >
              <ArrowUpRight className="size-4" aria-hidden="true" />
            </Link>
          </motion.div>
        </motion.div>
      </div>
    </section>
  )
}
