import { ModulePending } from '@/components/feedback/module-pending'
import { usePageTitle } from '@/lib/use-page-title'

export default function HelpPage() {
  usePageTitle('Help')

  return (
    <ModulePending
      eyebrow="Help centre"
      title="How can we help?"
      description="Support articles and contact details will be published here once the SLICKO support team confirms them."
    />
  )
}
