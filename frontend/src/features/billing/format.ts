import type { PlanView } from '@/shared/auth/entitlements';

export const formatPrice = (plan: PlanView, free: string) =>
  plan.price ? `${plan.currency} ${new Intl.NumberFormat().format(plan.price)}` : free;
