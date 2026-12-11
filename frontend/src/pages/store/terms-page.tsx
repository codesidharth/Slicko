import { ModulePending } from '@/components/feedback/module-pending'
import { usePageTitle } from '@/lib/use-page-title'

export default function TermsPage() {
  usePageTitle('Terms of use')

  return (
    <ModulePending
      eyebrow="Legal"
      title="Terms of use"
      description="The approved SLICKO terms of use will be published on this page."
    />
  )
}
