"""One-time codes sent by email."""
import threading

from django.conf import settings

from notifications.email import send_email

from .models import OTPVerification

SUBJECTS = {
    'registration': 'Confirm your email',
    'password_reset': 'Reset your password',
}

TEXT = """Your {app} code is {code}

It works for 10 minutes. Never share it with anyone; our team will not ask for it.
If you did not request this, you can ignore this email.
"""

HTML = """<div style="font-family:Arial,sans-serif;max-width:480px;margin:0 auto;color:#1e293b">
<h2>{subject}</h2>
<p>Enter this code to continue:</p>
<p style="font-size:32px;font-weight:bold;letter-spacing:8px">{code}</p>
<p>It works for 10 minutes. Never share it with anyone; our team will not ask for it.</p>
<p style="color:#64748b">If you did not request this, you can ignore this email.</p>
</div>"""


def issue_otp(email, purpose):
    """Replace any unused code for this address and email the new one."""
    OTPVerification.objects.filter(
        email__iexact=email, purpose=purpose, is_verified=False
    ).delete()
    otp = OTPVerification.objects.create(email=email, purpose=purpose)
    # Sent off-thread: a slow mail provider must not hold up the request.
    threading.Thread(target=deliver_otp, args=(otp,), daemon=True).start()
    return otp


def deliver_otp(otp):
    subject = SUBJECTS[otp.purpose]
    return send_email(
        otp.email,
        f'{subject} - {settings.APP_NAME}',
        TEXT.format(app=settings.APP_NAME, code=otp.otp_code),
        HTML.format(subject=subject, code=otp.otp_code),
    )
