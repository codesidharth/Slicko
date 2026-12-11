import { Link } from '@/lib/router'
import { AuthShell } from '@/components/auth/auth-shell'
import { ForgotPasswordForm } from '@/components/auth/forgot-password-form'
import { usePageTitle } from '@/lib/use-page-title'

export default function ForgotPasswordPage() {
  usePageTitle('Reset password')

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Reset your password"
      description="Enter the email on your account and we'll send a secure reset link."
      footer={
        <>
          {'Remembered it? '}
          <Link href="/login" className="font-medium text-foreground underline underline-offset-4">
            Back to sign in
          </Link>
        </>
      }
    >
      <ForgotPasswordForm />
    </AuthShell>
  )
}
