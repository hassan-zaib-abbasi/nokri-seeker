import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { http } from '@/shared/api/client';
import { MY_PLAN_KEY, type PlanRequest, type PlanView } from '@/shared/auth/entitlements';

export interface PaymentInfo {
  currency: string;
  instructions: string;
  methods: { name: string; details: string }[];
}

export const usePlans = () =>
  useQuery({
    queryKey: ['billing', 'plans'],
    queryFn: async () => (await http.get<PlanView[]>('/billing/plans')).data,
  });

export const usePaymentInfo = () =>
  useQuery({
    queryKey: ['billing', 'payment-info'],
    queryFn: async () => (await http.get<PaymentInfo>('/billing/payment-info')).data,
  });

export const useMyRequests = () =>
  useQuery({
    queryKey: ['billing', 'requests'],
    queryFn: async () => (await http.get<PlanRequest[]>('/billing/requests')).data,
  });

const useInvalidate = () => {
  const queryClient = useQueryClient();
  return () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: MY_PLAN_KEY }),
      queryClient.invalidateQueries({ queryKey: ['billing', 'requests'] }),
    ]);
};

export interface UpgradeInput {
  plan_key: string;
  payment_method: string;
  transaction_ref: string;
  note: string;
  proof: File;
}

export const useRequestUpgrade = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (input: UpgradeInput) => {
      const form = new FormData();
      form.append('plan_key', input.plan_key);
      form.append('payment_method', input.payment_method);
      form.append('transaction_ref', input.transaction_ref);
      if (input.note.trim()) form.append('note', input.note);
      form.append('proof', input.proof);
      return (await http.post<PlanRequest>('/billing/requests', form)).data;
    },
    onSuccess: invalidate,
  });
};

export const useCancelRequest = () => {
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: async (id: string) =>
      (await http.post<PlanRequest>(`/billing/requests/${id}/cancel`)).data,
    onSuccess: invalidate,
  });
};
