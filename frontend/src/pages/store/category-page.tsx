import { useParams } from 'react-router-dom'
import { ModulePending } from '@/components/feedback/module-pending'
import { categoryFixtures } from '@/lib/fixtures'
import { usePageTitle } from '@/lib/use-page-title'
import NotFoundPage from '@/pages/not-found-page'

export default function CategoryPage() {
  const { slug } = useParams<{ slug: string }>()
  const category = categoryFixtures.find((item) => item.slug === slug)
  usePageTitle(category?.name ?? 'Category')

  if (!category) return <NotFoundPage />

  return (
    <ModulePending
      eyebrow={`Department · ${category.name}`}
      title={`${category.name} opens soon.`}
      description={`${category.blurb}. Product listings for this department load from the catalog service when it launches.`}
      module="Arrives with Module 2 · Catalog & search"
      action={{ href: '/', label: 'Back to all departments' }}
    />
  )
}
