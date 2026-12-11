import { Link } from '@/lib/router'
import { Suspense } from 'react'
import { AuthShell } from '@/components/auth/auth-shell'
import { LoginForm } from '@/components/auth/login-form'
import { usePageTitle } from '@/lib/use-page-title'

export default function LoginPage() {
  usePageTitle('Sign in')

  return (
    <AuthShell
      eyebrow="Welcome back"
      title="Sign in to SLICKO"
      description="Pick up your saved addresses, orders and wishlist across web and mobile."
      footer={
        <>
          {'New to SLICKO? '}
          <Link href="/register" className="font-medium text-foreground underline underline-offset-4">
            Create an account
          </Link>
        </>
      }
    >
      <Suspense>
        <LoginForm />
      </Suspense>
    </AuthShell>
  )
}
