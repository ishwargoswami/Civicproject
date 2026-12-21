"""Privacy-preserving AI decision logging helpers (keyed HMAC hash, never raw PII)."""
from __future__ import annotations

import hashlib
import hmac
from typing import Any, Dict, Optional

from django.conf import settings

from .models import AIDecisionLog


def hash_input_payload(*parts: Any) -> str:
    """Return deterministic HMAC-SHA256 hex digest using server SECRET_KEY."""
    joined = '|'.join(str(part or '').strip() for part in parts)
    key = (getattr(settings, 'SECRET_KEY', '') or 'dev-fallback-key').encode('utf-8')
    return hmac.new(key, joined.encode('utf-8'), hashlib.sha256).hexdigest()


def record_ai_decision(
    *,
    user,
    endpoint: str,
    model_version: str,
    input_hash: str,
    output_summary: Dict[str, Any],
    accepted: Optional[bool] = None,
) -> AIDecisionLog:
    auth_user = user if (user is not None and getattr(user, 'is_authenticated', False)) else None
    return AIDecisionLog.objects.create(
        user=auth_user,
        endpoint=endpoint[:120],
        model_version=model_version[:64],
        input_hash=input_hash[:64],
        output_summary=output_summary,
        accepted=accepted,
    )


def update_decision_acceptance(*, decision_id, user, accepted: bool) -> Optional[AIDecisionLog]:
    qs = AIDecisionLog.objects.filter(id=decision_id)
    if user is not None and getattr(user, 'is_authenticated', False):
        qs = qs.filter(user=user)
    else:
        return None
    log = qs.first()
    if not log:
        return None
    log.accepted = bool(accepted)
    log.save(update_fields=['accepted'])
    return log
