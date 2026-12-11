import { ModulePending } from '@/components/feedback/module-pending'
import { usePageTitle } from '@/lib/use-page-title'

export default function PrivacyPage() {
  usePageTitle('Privacy policy')

  return (
    <ModulePending
      eyebrow="Legal"
      title="Privacy policy"
      description="The approved SLICKO privacy policy will be published on this page."
    />
  )
}
