import { Link } from '@/lib/router'
import { Suspense } from 'react'
import { AuthShell } from '@/components/auth/auth-shell'
import { RegisterForm } from '@/components/auth/register-form'
import { usePageTitle } from '@/lib/use-page-title'

export default function RegisterPage() {
  usePageTitle('Create account')

  return (
    <AuthShell
      eyebrow="Create account"
      title="Join SLICKO"
      description="One account for every department. It takes less than a minute."
      footer={
        <>
          {'Already have an account? '}
          <Link href="/login" className="font-medium text-foreground underline underline-offset-4">
            Sign in
          </Link>
        </>
      }
    >
      <Suspense>
        <RegisterForm />
      </Suspense>
    </AuthShell>
  )
}
