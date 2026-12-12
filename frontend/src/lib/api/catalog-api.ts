
import { apiRequest } from './client'
import type {
  CatalogBrand,
  Category,
  CategoryDetail,
  ProductDetail,
  ProductFilters,
  ProductListResponse,
} from '@/types/catalog'

function buildQuery(filters: ProductFilters = {}): string {
  const params = new URLSearchParams()

  Object.entries(filters).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      params.set(key, String(value))
    }
  })

  const query = params.toString()
  return query ? `?${query}` : ''
}

/**
 * Fetch the public category tree.
 */
export function getCategories(signal?: AbortSignal): Promise<Category[]> {
  return apiRequest<Category[]>('/categories/', { signal })
}

/**
 * Fetch one category with breadcrumbs and children.
 */
export function getCategory(
  slug: string,
  signal?: AbortSignal,
): Promise<CategoryDetail> {
  return apiRequest<CategoryDetail>(
    `/categories/${encodeURIComponent(slug)}/`,
    { signal },
  )
}

/**
 * Fetch products with optional filters and pagination.
 */
export function getProducts(
  filters: ProductFilters = {},
  signal?: AbortSignal,
): Promise<ProductListResponse> {
  return apiRequest<ProductListResponse>(
    `/products/${buildQuery(filters)}`,
    { signal },
  )
}

/**
 * Fetch a single product using its slug.
 */
export function getProduct(
  slug: string,
  signal?: AbortSignal,
): Promise<ProductDetail> {
  return apiRequest<ProductDetail>(
    `/products/${encodeURIComponent(slug)}/`,
    { signal },
  )
}

/**
 * Fetch brands that have purchasable products. Pass the category slug and/or
 * search text of the product list being viewed so the brand list (and its
 * counts) match what the shopper is looking at.
 */
export function getBrands(
  scope: { category?: string; search?: string } = {},
  signal?: AbortSignal,
): Promise<CatalogBrand[]> {
  return apiRequest<CatalogBrand[]>(
    `/brands/${buildQuery({ category: scope.category, search: scope.search })}`,
    { signal },
  )
}
