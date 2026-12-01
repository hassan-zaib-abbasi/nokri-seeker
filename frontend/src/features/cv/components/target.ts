import type { JobTarget } from '../api';

export type TargetMode = 'application' | 'text' | 'none';

export const hasTarget = (mode: TargetMode, value: JobTarget) =>
  mode === 'none' ||
  Boolean(value.job_id) ||
  (mode === 'application' && Boolean(value.application_id)) ||
  (mode === 'text' && (value.job_text?.trim().length ?? 0) > 40);
