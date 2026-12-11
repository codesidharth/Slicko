import { AccountOverview } from '@/components/account/account-overview'
import { usePageTitle } from '@/lib/use-page-title'

export default function AccountPage() {
  usePageTitle('Your account')

  return <AccountOverview />
}
