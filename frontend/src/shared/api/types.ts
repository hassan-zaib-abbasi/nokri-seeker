export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

export interface PageQuery {
  page?: number;
  page_size?: number;
}

export interface ApiErrorBody {
  error: {
    code: string;
    message: string;
    details: unknown;
    request_id: string | null;
  };
}

export interface TokenResponse {
  access_token: string;
  token_type: 'bearer';
  expires_in: number;
  must_change_password: boolean;
}

export type UserStatus = 'active' | 'disabled';

export interface User {
  id: string;
  email: string;
  full_name: string;
  roles: string[];
  status: UserStatus;
  must_change_password: boolean;
  feature_flags: Record<string, boolean>;
  created_at: string;
  updated_at: string;
  last_login_at: string | null;
}

export interface Me extends User {
  permissions: string[];
}
