import { useForm, type UseFormReturnType } from '@mantine/form';
import type { ProfileContent } from './api';

export type ProfileForm = UseFormReturnType<ProfileContent>;

/** Inputs need strings; the API uses null for "unknown". Convert at the edges only. */
const blankToNull = <T>(value: T): T | null =>
  typeof value === 'string' && value.trim() === '' ? null : value;

const clean = (value: unknown): unknown => {
  if (Array.isArray(value)) return value.map(clean);
  if (value && typeof value === 'object') {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, clean(v)]));
  }
  return blankToNull(value);
};

export const toApi = (values: ProfileContent): ProfileContent => {
  const cleaned = clean(values) as ProfileContent;
  return { ...cleaned, full_name: values.full_name.trim() };
};

export const useProfileForm = (initial: ProfileContent) =>
  useForm<ProfileContent>({
    initialValues: initial,
    validate: {
      full_name: (v) => (v.trim() ? null : 'required'),
      skills: { name: (v) => (v.trim() ? null : 'required') },
      experience: {
        title: (v) => (v.trim() ? null : 'required'),
        company: (v) => (v.trim() ? null : 'required'),
      },
      education: {
        degree: (v) => (v.trim() ? null : 'required'),
        institution: (v) => (v.trim() ? null : 'required'),
      },
    },
  });

export const str = (value: string | null | undefined) => value ?? '';
