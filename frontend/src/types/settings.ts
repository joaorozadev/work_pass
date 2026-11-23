export interface AppSettingsRead {
  gemini_api_key_configured: boolean;
  gemini_api_key_masked: string | null;
  gemini_model: string;
  groq_api_key_configured: boolean;
  groq_api_key_masked: string | null;
  groq_model: string;
  ollama_base_url: string;
  ollama_model: string;
  llm_priority_order: string;
  imap_enabled: boolean;
  imap_host: string;
  imap_port: number;
  imap_user: string;
  imap_app_password_configured: boolean;
  imap_app_password_masked: string | null;
  imap_sync_interval_minutes: number;
  imap_lookback_days: number;
  scheduler_enabled: boolean;
  scrape_sync_interval_hours: number;
  default_search_country: string;
  default_search_terms: string[];
  inhire_tenants: string[];
}

export interface AppSettingsUpdate {
  gemini_api_key?: string | null;
  clear_gemini_api_key?: boolean;
  gemini_model?: string | null;
  groq_api_key?: string | null;
  clear_groq_api_key?: boolean;
  groq_model?: string | null;
  ollama_base_url?: string | null;
  ollama_model?: string | null;
  llm_priority_order?: string | null;
  imap_enabled?: boolean | null;
  imap_host?: string | null;
  imap_port?: number | null;
  imap_user?: string | null;
  imap_app_password?: string | null;
  clear_imap_app_password?: boolean;
  imap_sync_interval_minutes?: number | null;
  imap_lookback_days?: number | null;
  scheduler_enabled?: boolean | null;
  scrape_sync_interval_hours?: number | null;
  default_search_country?: string | null;
  default_search_terms?: string[] | null;
  inhire_tenants?: string[] | null;
}
