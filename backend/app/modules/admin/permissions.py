from app.core.auth import ADMIN_AREA_PERMISSION
from app.core.modules import PermissionSpec

ADMIN_ACCESS = ADMIN_AREA_PERMISSION
USERS_READ = "users:read"
USERS_MANAGE = "users:manage"

PERMISSIONS = [
    PermissionSpec(ADMIN_ACCESS, "Open the Admin Portal"),
    PermissionSpec(USERS_READ, "View users and their activity"),
    PermissionSpec(USERS_MANAGE, "Create, edit, disable, delete users and reset passwords"),
]
