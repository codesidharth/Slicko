import { ModulePending } from '@/components/feedback/module-pending'
import { useSearchParams } from '@/lib/router'
import { usePageTitle } from '@/lib/use-page-title'

export default function SearchPage() {
  usePageTitle('Search')
  const q = useSearchParams().get('q')
  const query = q?.trim().slice(0, 120)

  return (
    <ModulePending
      eyebrow={query ? `Search · “${query}”` : 'Search'}
      title={query ? 'Search is almost here.' : 'What are you looking for?'}
      description="Keyword search with filters and sorting is part of the catalog release. We will keep your query in the URL so results load here once it's live."
      module="Arrives with Module 2 · Catalog & search"
    />
  )
}
