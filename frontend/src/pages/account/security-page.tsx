import { SecurityView } from '@/components/account/security-view'
import { usePageTitle } from '@/lib/use-page-title'

export default function SecurityPage() {
  usePageTitle('Security')

  return <SecurityView />
}
