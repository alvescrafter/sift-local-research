import type {
  ChatRequest, Conversation, ConversationDetail, CreateConversation, ModelInfo,
  PlanResponse, ProviderHealth, ProviderKind, ResearchReport, ResearchRequest, Settings, StreamEvent,
} from './apiTypes';

const API_ROOT = '/api';

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_ROOT}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  });
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch { /* Keep HTTP fallback for non-JSON errors. */ }
    throw new Error(message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  settings: () => request<Settings>('/settings'),
  saveSettings: (settings: Settings) => request<Settings>('/settings', { method: 'PUT', body: JSON.stringify(settings) }),
  clearCache: () => request<void>('/cache', { method: 'DELETE' }),
  models: (provider: ProviderKind) => request<ModelInfo[]>(`/providers/${provider}/models`),
  health: (provider: ProviderKind) => request<ProviderHealth>(`/providers/${provider}/health`),
  conversations: () => request<Conversation[]>('/conversations'),
  conversation: (id: string) => request<ConversationDetail>(`/conversations/${id}`),
  createConversation: (data: CreateConversation) => request<Conversation>('/conversations', { method: 'POST', body: JSON.stringify(data) }),
  deleteConversation: (id: string) => request<void>(`/conversations/${id}`, { method: 'DELETE' }),
  plan: (question: string, mode: string) => request<PlanResponse>('/research/plan', { method: 'POST', body: JSON.stringify({ question, mode }) }),
  reports: (conversationId: string) => request<ResearchReport[]>(`/conversations/${conversationId}/research`),
  report: (runId: string) => request<ResearchReport>(`/research/${runId}`),
  cancel: (runId: string) => request<{ cancelled: boolean }>(`/runs/${runId}/cancel`, { method: 'POST' }),
};

export async function streamRequest(
  path: string, body: ChatRequest | ResearchRequest,
  onEvent: (event: StreamEvent) => void, signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${API_ROOT}${path}`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body), signal,
  });
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new Error(data?.detail || `Request failed (${response.status})`);
  }
  if (!response.body) throw new Error('Streaming is not supported by this browser.');
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  const processBlock = (block: string) => {
    const data = block.split('\n').filter(line => line.startsWith('data:')).map(line => line.slice(5).trim()).join('\n');
    if (data) onEvent(JSON.parse(data) as StreamEvent);
  };
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || '';
    blocks.forEach(processBlock);
    if (done) break;
  }
  if (buffer.trim()) processBlock(buffer);
}
