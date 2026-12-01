from app.core.modules import PermissionSpec

JOBS_MANAGE = "jobs:manage"

PERMISSIONS = [PermissionSpec(JOBS_MANAGE, "View background job runs and trigger jobs")]
