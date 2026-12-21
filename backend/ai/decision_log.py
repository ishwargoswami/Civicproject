"""Privacy-preserving AI decision logging helpers (hashed input, never raw PII)."""
from __future__ import annotations

import hashlib
from typing import Any, Dict, Optional

from .models import AIDecisionLog


def hash_input_payload(*parts: Any) -> str:
    """Return deterministic SHA-256 hex digest of normalized input text."""
    joined = '|'.join(str(part or '').strip() for part in parts)
    return hashlib.sha256(joined.encode('utf-8')).hexdigest()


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
