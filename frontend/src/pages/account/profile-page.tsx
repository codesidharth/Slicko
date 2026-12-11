import { ProfileView } from '@/components/account/profile-view'
import { usePageTitle } from '@/lib/use-page-title'

export default function ProfilePage() {
  usePageTitle('Profile')

  return <ProfileView />
}
