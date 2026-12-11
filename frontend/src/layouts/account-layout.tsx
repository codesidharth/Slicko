import { Outlet } from 'react-router-dom'
import { AccountNav } from '@/components/account/account-nav'
import { RequireAuth } from '@/components/account/require-auth'

export default function AccountLayout() {
  return (
    <RequireAuth>
      <div className="mx-auto grid max-w-7xl gap-8 px-4 pt-8 pb-8 md:px-8 lg:grid-cols-[220px_minmax(0,1fr)] lg:gap-14 lg:pt-14">
        <aside className="lg:sticky lg:top-36 lg:self-start">
          <AccountNav />
        </aside>
        <div className="min-w-0">
          <Outlet />
        </div>
      </div>
    </RequireAuth>
  )
}
