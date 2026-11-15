"""Minimal append-only audit writer. No sensitive request bodies are recorded."""
import logging
from src.persistence.db import session_scope, is_db_configured
from src.persistence.schema import AuditLog
log = logging.getLogger(__name__)

def write_audit_log(action: str, resource: str, resource_id=None, user_id=None, success=True,
                    ip_address=None, request_id=None, endpoint=None, http_method=None, extra_data=None):
    if not is_db_configured():
        return False
    try:
        # Restrict metadata to non-identifying keys; never persist raw PII.
        allowed = {'anonymous','has_customer','risk_level','prediction_claimed',
                   'customer_linked','claim_token_provided','status','seed','mail_sent','smtp_configured','found','changes'}
        metadata = {k:v for k,v in (extra_data or {}).items() if k in allowed}
        with session_scope() as s:
            s.add(AuditLog(action=action, resource=resource, resource_id=resource_id,
                           user_id=user_id, success=success, ip_address=ip_address,
                           request_id=request_id, endpoint=endpoint, http_method=http_method,
                           extra_data=metadata))
        return True
    except Exception:
        log.exception('Audit persistence error')
        return False
