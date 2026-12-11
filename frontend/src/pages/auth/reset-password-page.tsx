import { Link } from '@/lib/router'
import { AuthShell } from '@/components/auth/auth-shell'
import { ResetPasswordForm } from '@/components/auth/reset-password-form'
import { usePageTitle } from '@/lib/use-page-title'

export default function ResetPasswordPage() {
  usePageTitle('Choose a new password')

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Choose a new password"
      description="Pick something you don't use anywhere else. You'll be signed out of all your devices."
      footer={
        <>
          {'Changed your mind? '}
          <Link href="/login" className="font-medium text-foreground underline underline-offset-4">
            Back to sign in
          </Link>
        </>
      }
    >
      <ResetPasswordForm />
    </AuthShell>
  )
}
