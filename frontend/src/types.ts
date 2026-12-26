export type ProviderKind = 'ollama' | 'lmstudio';
export type ResearchMode = 'fast' | 'research' | 'deep';
export type Mode = 'chat' | 'research';

export interface Settings {
  provider: ProviderKind;
  ollama_base_url: string;
  lmstudio_base_url: string;
  model: string;
  research_model: string;
  temperature: number;
  max_tokens: number;
  context_limit: number;
  disable_reasoning: boolean;
  searxng_url: string;
  search_providers: string[];
  research_mode: ResearchMode;
  max_queries: number | null;
  max_pages: number | null;
  max_rounds: number | null;
  request_timeout: number;
  cache_ttl_seconds: number;
  include_domains: string[];
  exclude_domains: string[];
  date_from: string | null;
  date_to: string | null;
  evidence_token_budget: number;
}

export interface ModelInfo { id: string; name: string; provider: ProviderKind; size?: number | null }
export interface ProviderHealth { provider: ProviderKind; available: boolean; base_url: string; detail: string }
export interface Conversation { id: string; title: string; mode: Mode; created_at: string; updated_at: string }
export interface Message {
  id: string; conversation_id: string; role: 'user' | 'assistant'; content: string;
  provider?: ProviderKind | null; model?: string | null; run_id?: string | null; created_at: string;
}
export interface ConversationDetail extends Conversation { messages: Message[] }
export interface Source {
  id: string; run_id: string; url: string; canonical_url: string; title: string; domain: string;
  status: 'fetched' | 'failed' | 'cached'; error?: string | null; published_at?: string | null;
}
export interface Passage { id: string; source_id: string; text: string; position: number; score: number }
export interface ResearchReport {
  id: string; conversation_id: string; question: string; answer: string; mode: ResearchMode;
  status: string; queries: string[]; sources: Source[]; passages: Passage[]; warnings: string[];
  settings: Record<string, unknown>; created_at: string; completed_at: string | null;
}
export interface PlanResponse { queries: string[]; mode: ResearchMode; max_pages: number; max_rounds: number; planning_notice: string | null }

export type StreamEvent = {
  type: string; run_id?: string; conversation_id?: string; assistant_message_id?: string;
  text?: string; content?: string; status?: string; message?: string; code?: string; stage?: string;
  round?: number; completed?: number; total?: number; queries?: string[]; editable?: boolean;
  count?: number; source?: Source; sources?: Source[]; passages?: Passage[]; warnings?: string[];
};
