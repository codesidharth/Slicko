
export interface Category {
  id: number
  name: string
  slug: string
  description: string | null
  image_url: string | null
  depth: number
  product_count: number
  children: Category[]
}

export interface CategoryBreadcrumb {
  id: number
  name: string
  slug: string
}

export interface CategoryDetail extends Omit<Category, 'children'> {
  breadcrumbs: CategoryBreadcrumb[]
  children: Category[]
}

/** A brand returned by GET /brands/ (only brands with purchasable products). */
export interface CatalogBrand {
  id: number
  name: string
  slug: string
  logo_url: string | null
  product_count: number
}

export interface ProductCategory {
  id: number
  name: string
  slug: string
}

export interface ProductBrand {
  name: string
  slug: string
  logo_url: string | null
}

export interface ProductImage {
  url: string
  thumbnail_url: string | null
  alt_text: string | null
  is_primary: boolean
}

export interface ProductVariantSummary {
  public_id: string
  name: string | null
  selling_price: string
  mrp: string
  available_quantity: number
  stock_status?: string
  is_in_stock: boolean
  is_orderable: boolean
}

export interface Product {
  public_id: string
  name: string
  slug: string
  short_description: string
  category: ProductCategory
  brand: ProductBrand | null
  variant: ProductVariantSummary | null
  images: ProductImage[]
  avg_rating: string | number
  rating_count: number
  is_returnable: boolean
  return_window_days: number
  is_cod_available: boolean
}

export interface ProductListResponse {
  count: number
  page: number
  page_size: number
  total_pages: number
  next: number | null
  previous: number | null
  results: Product[]
}

export interface ProductAttribute {
  name: string
  slug: string
  display_type: string
  value: string
  value_slug: string
  color_hex: string | null
}

export interface ProductVariantDetail {
  public_id: string
  name: string | null
  mrp: string
  selling_price: string
  weight_grams: number | null
  length_mm: number | null
  width_mm: number | null
  height_mm: number | null
  is_default: boolean
  available_quantity: number
  is_in_stock: boolean
  is_orderable: boolean
  attributes: ProductAttribute[]
}

export interface ProductMedia {
  media_type: 'image' | 'video'
  url: string
  thumbnail_url: string | null
  alt_text: string | null
  sort_order: number
  is_primary: boolean
  variant_public_id: string | null
}

export interface ProductReviewMedia {
  url: string
}

export interface ProductReview {
  rating: number
  title: string
  body: string
  is_verified_purchase: boolean
  helpful_count: number
  created_at: string
  media: ProductReviewMedia[]
}

export interface ProductDetail extends Omit<Product, 'variant' | 'images'> {
  description: string
  specifications: Record<string, unknown>
  variants: ProductVariantDetail[]
  media: ProductMedia[]
  reviews: ProductReview[]
  created_at: string
  updated_at: string
}

export type ProductSort =
  | 'newest'
  | 'price_asc'
  | 'price_desc'
  | 'popularity'
  | 'rating'
  | 'relevance'

export interface ProductFilters {
  search?: string
  category?: string
  brand?: string
  min_price?: number
  max_price?: number
  sort?: ProductSort
  page?: number
  page_size?: number
}
