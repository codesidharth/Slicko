import { useEffect, useState } from 'react'
import { getCategories } from '@/lib/api/catalog-api'
import type { Category } from '@/types/catalog'

const CACHE_MS = 5 * 60 * 1000

let cached: { data: Category[]; at: number } | null = null
let inflight: Promise<Category[]> | null = null

function loadCategories(): Promise<Category[]> {
  if (cached && Date.now() - cached.at < CACHE_MS) return Promise.resolve(cached.data)
  inflight ??= getCategories()
    .then((data) => {
      cached = { data, at: Date.now() }
      return data
    })
    .finally(() => {
      inflight = null
    })
  return inflight
}

/** Flatten a category tree into one list (parents before children). */
export function flattenCategories(categories: Category[]): Category[] {
  return categories.flatMap((category) => [category, ...flattenCategories(category.children ?? [])])
}

interface CategoriesState {
  categories: Category[]
  loading: boolean
  error: unknown
}

/**
 * Public category tree from the backend. Shared between the header, home page
 * and filters: one request is made and reused for a few minutes.
 */
export function useCategories(): CategoriesState & { retry: () => void } {
  const [state, setState] = useState<CategoriesState>(() => ({
    categories: cached?.data ?? [],
    loading: cached === null,
    error: null,
  }))
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let active = true
    loadCategories()
      .then((categories) => {
        if (active) setState({ categories, loading: false, error: null })
      })
      .catch((error: unknown) => {
        if (active) setState((current) => ({ ...current, loading: false, error }))
      })
    return () => {
      active = false
    }
  }, [attempt])

  return {
    ...state,
    retry: () => {
      setState((current) => ({ ...current, loading: true, error: null }))
      setAttempt((value) => value + 1)
    },
  }
}
