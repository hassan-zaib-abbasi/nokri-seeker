export interface ConfigField {
  key: string;
  label: string;
  kind: 'text' | 'secret' | 'number' | 'list' | 'boolean';
  required: boolean;
  help: string | null;
  user_overridable: boolean;
}

export interface Health {
  status: 'ok' | 'error' | 'not_configured' | 'unknown';
  message: string | null;
  latency_ms: number | null;
  checked_at: string | null;
}

export interface SourceView {
  descriptor: {
    key: string;
    name: string;
    description: string;
    website: string;
    attribution: string | null;
    fields: ConfigField[];
    capabilities: { searchable: boolean };
  };
  enabled: boolean;
  configured: boolean;
  missing: string[];
  values: { key: string; value: unknown; has_value: boolean }[];
  health: Health | null;
  last_sync_at: string | null;
  last_sync_count: number;
  user_enabled?: boolean;
  uses_own_key?: boolean;
}
