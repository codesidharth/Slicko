"""Development email backend: prints the email as plain, copy-pasteable text.

Django's stock console backend prints the raw MIME message. Long lines (like a reset link) come out
quoted-printable encoded ("=3D" for "=", "=" at line ends), so the link copied from the terminal is broken.
This backend prints the decoded subject and body instead. In production set EMAIL_BACKEND to a real one (SMTP, SES, ...).
"""
from django.core.mail.backends.console import EmailBackend as ConsoleEmailBackend


class ReadableConsoleEmailBackend(ConsoleEmailBackend):
    def write_message(self, message):
        rule = "-" * 72
        self.stream.write(
            f"\n{rule}\nEMAIL\nFrom:    {message.from_email}\nTo:      {', '.join(message.to)}\n"
            f"Subject: {message.subject}\n\n{message.body}\n{rule}\n"
        )
