import { isAxiosError } from 'axios';
import type { ApiErrorBody } from './types';

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: unknown = null,
    readonly requestId: string | null = null,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const isErrorBody = (data: unknown): data is ApiErrorBody =>
  typeof data === 'object' && data !== null && 'error' in data;

export const toApiError = (error: unknown): ApiError => {
  if (error instanceof ApiError) return error;
  if (isAxiosError(error)) {
    const data: unknown = error.response?.data;
    if (isErrorBody(data)) {
      const { code, message, details, request_id } = data.error;
      return new ApiError(error.response?.status ?? 0, code, message, details, request_id);
    }
    return new ApiError(error.response?.status ?? 0, 'network_error', error.message);
  }
  return new ApiError(0, 'unknown_error', error instanceof Error ? error.message : String(error));
};
