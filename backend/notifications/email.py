"""One way to send email: Brevo, Resend or SMTP, whichever is configured."""
import logging

import requests
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


def email_configured():
    return bool(
        settings.BREVO_API_KEY
        or settings.RESEND_API_KEY
        or (settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)
    )


def send_email(to, subject, text, html=None):
    """Return True when the provider accepted the message. Never raises."""
    # A newline in a header would let a report title inject other headers.
    subject = ' '.join(subject.split())
    try:
        if settings.BREVO_API_KEY:
            payload = {
                'sender': {'name': settings.APP_NAME, 'email': settings.DEFAULT_FROM_EMAIL},
                'to': [{'email': to}],
                'subject': subject,
                'textContent': text,
            }
            if html:
                payload['htmlContent'] = html
            _post(
                'https://api.brevo.com/v3/smtp/email',
                {'api-key': settings.BREVO_API_KEY}, payload,
            )
        elif settings.RESEND_API_KEY:
            payload = {
                'from': settings.DEFAULT_FROM_EMAIL,
                'to': [to],
                'subject': subject,
                'text': text,
            }
            if html:
                payload['html'] = html
            _post(
                'https://api.resend.com/emails',
                {'Authorization': f'Bearer {settings.RESEND_API_KEY}'}, payload,
            )
        elif email_configured():
            send_mail(subject, text, settings.DEFAULT_FROM_EMAIL, [to], html_message=html)
        else:
            logger.info('Email is not configured; message skipped')
            return False
    except Exception:
        logger.exception('Email delivery failed')
        return False
    return True


def _post(url, headers, payload):
    response = requests.post(url, headers=headers, json=payload, timeout=10)
    response.raise_for_status()
