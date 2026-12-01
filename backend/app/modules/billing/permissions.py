from app.core.modules import PermissionSpec

BILLING_MANAGE = "billing:manage"

PERMISSIONS = [
    PermissionSpec(BILLING_MANAGE, "Manage plans, user features and payment requests"),
]
