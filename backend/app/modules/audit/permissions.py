from app.core.modules import PermissionSpec

AUDIT_READ = "audit:read"

PERMISSIONS = [PermissionSpec(AUDIT_READ, "View the audit log of admin actions")]
