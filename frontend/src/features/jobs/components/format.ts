import type { Job } from '../api';

export const formatSalary = (job: Job): string | null => {
  if (job.salary_min === null && job.salary_max === null) return null;
  const fmt = (n: number) =>
    new Intl.NumberFormat(undefined, {
      notation: n >= 100000 ? 'compact' : 'standard',
      maximumFractionDigits: 1,
    }).format(n);
  const range =
    job.salary_min !== null && job.salary_max !== null && job.salary_min !== job.salary_max
      ? `${fmt(job.salary_min)}–${fmt(job.salary_max)}`
      : fmt(job.salary_max ?? job.salary_min ?? 0);
  return [job.salary_currency, range, job.salary_period ? `/ ${job.salary_period}` : null]
    .filter(Boolean)
    .join(' ');
};

export const daysAgo = (iso: string | null): number | null =>
  iso ? Math.max(0, Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000)) : null;

export const scoreColor = (score: number) =>
  score >= 75 ? 'green' : score >= 50 ? 'amber' : 'red';
