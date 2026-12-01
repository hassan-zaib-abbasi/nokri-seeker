import { http } from '@/shared/api/client';

export const fetchBlob = async (url: string, params?: object): Promise<Blob> =>
  (await http.get<Blob>(url, { params, responseType: 'blob' })).data;

/** Browsers need a real anchor click to save a blob under a chosen name. */
export const saveBlob = (blob: Blob, filename: string): void => {
  const href = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = href;
  anchor.download = filename;
  anchor.click();
  window.setTimeout(() => {
    URL.revokeObjectURL(href);
  }, 1000);
};

export const downloadFile = async (url: string, filename: string, params?: object) => {
  saveBlob(await fetchBlob(url, params), filename);
};

export const formatBytes = (bytes: number): string => {
  const units = ['B', 'KB', 'MB', 'GB'];
  let value = bytes;
  let unit = 0;
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024;
    unit += 1;
  }
  return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit] ?? 'B'}`;
};
