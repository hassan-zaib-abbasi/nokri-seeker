from app.core.modules import PermissionSpec

AI_USAGE_READ = "ai_usage:read"
AI_QUOTAS_MANAGE = "ai_quotas:manage"
AI_PRICING_MANAGE = "ai_pricing:manage"

PERMISSIONS = [
    PermissionSpec(AI_USAGE_READ, "View AI usage and cost for all users"),
    PermissionSpec(AI_QUOTAS_MANAGE, "Set AI quotas and feature access per user"),
    PermissionSpec(AI_PRICING_MANAGE, "Edit model pricing used for cost calculation"),
]
