import type { ProviderKind } from './types';

export interface ChatRequest { conversation_id?: string | null; content: string; provider?: ProviderKind; model?: string }
export interface ResearchRequest {
  conversation_id?: string | null; question: string; queries?: string[] | null;
  mode?: string; refresh_cache?: boolean;
}
export interface CreateConversation { title?: string; mode?: 'chat' | 'research' }
export type { Conversation, ConversationDetail, ModelInfo, PlanResponse, ProviderHealth, ProviderKind, ResearchReport, Settings, StreamEvent } from './types';
