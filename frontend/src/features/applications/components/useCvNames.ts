import { useDocuments } from '@/features/documents';

/** The user's CVs from Documents, for showing which CV an application used. */
export const useCvOptions = () => {
  const documents = useDocuments({ kind: 'cv', page_size: 100 });
  const items = documents.data?.items ?? [];
  const names = new Map(items.map((d) => [d.id, d.name]));
  const options = items.map((d) => ({ value: d.id, label: `${d.name} (.${d.extension})` }));
  return { names, options };
};
