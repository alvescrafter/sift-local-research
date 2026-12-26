import { useCallback, useEffect, useRef, useState } from 'react';
import { api, streamRequest } from '../api';
import type {
  Conversation, ConversationDetail, Message, Mode, ModelInfo, ProviderHealth,
  ProviderKind, ResearchReport, Settings, StreamEvent,
} from '../types';

export function useWorkspace() {
  const [settings, setSettings] = useState<Settings | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [current, setCurrent] = useState<ConversationDetail | null>(null);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [health, setHealth] = useState<ProviderHealth | null>(null);
  const [reports, setReports] = useState<ResearchReport[]>([]);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const abortRef = useRef<AbortController | null>(null);
  const runIdRef = useRef<string | null>(null);

  const showError = useCallback((reason: unknown) => {
    setError(reason instanceof Error ? reason.message : 'Something went wrong.');
  }, []);

  const loadConversation = useCallback(async (id: string) => {
    try {
      const detail = await api.conversation(id);
      setCurrent(detail);
      setReports(detail.mode === 'research' ? await api.reports(id) : []);
      setError('');
    } catch (reason) { showError(reason); }
  }, [showError]);

  useEffect(() => {
    Promise.all([api.settings(), api.conversations()]).then(([saved, savedConversations]) => {
      setSettings(saved);
      setConversations(savedConversations);
      if (savedConversations[0]) void loadConversation(savedConversations[0].id);
    }).catch(showError).finally(() => setLoading(false));
  }, [loadConversation, showError]);

  const refreshModels = useCallback(async (provider: ProviderKind) => {
    setHealth(null);
    try {
      const [availableModels, providerHealth] = await Promise.all([api.models(provider), api.health(provider)]);
      setModels(availableModels);
      setHealth(providerHealth);
      setSettings(previous => {
        if (!previous) return previous;
        const available = availableModels.some(model => model.id === previous.model);
        return { ...previous, provider, model: available ? previous.model : availableModels[0]?.id || '' };
      });
      setError('');
    } catch (reason) {
      setModels([]);
      try { setHealth(await api.health(provider)); } catch { /* The original error is more useful. */ }
      showError(reason);
    }
  }, [showError]);

  useEffect(() => { if (settings) void refreshModels(settings.provider); }, [settings?.provider, refreshModels]);

  const newConversation = useCallback(async (mode: Mode) => {
    try {
      const created = await api.createConversation({ title: mode === 'research' ? 'New research' : 'New conversation', mode });
      setConversations(previous => [created, ...previous]);
      setCurrent({ ...created, messages: [] });
      setReports([]);
      setError('');
    } catch (reason) { showError(reason); }
  }, [showError]);

  const removeConversation = useCallback(async (id: string) => {
    try {
      await api.deleteConversation(id);
      const remaining = conversations.filter(item => item.id !== id);
      setConversations(remaining);
      if (current?.id === id) {
        setCurrent(null); setReports([]);
        if (remaining[0]) await loadConversation(remaining[0].id);
      }
    } catch (reason) { showError(reason); }
  }, [conversations, current?.id, loadConversation, showError]);

  const persistSettings = useCallback(async (updated: Settings) => {
    try {
      const saved = await api.saveSettings(updated);
      setSettings(saved); setError('');
      return saved;
    } catch (reason) { showError(reason); throw reason; }
  }, [showError]);

  const handleEvent = useCallback((event: StreamEvent, pending: Message[]) => {
    if (event.type === 'run_start') {
      runIdRef.current = event.run_id || null;
      if (event.conversation_id) {
        setCurrent(previous => previous?.id === event.conversation_id ? previous : {
          id: event.conversation_id!, title: pending[0]?.content.slice(0, 80) || 'New conversation',
          mode: 'chat', created_at: new Date().toISOString(), updated_at: new Date().toISOString(), messages: pending,
        });
      }
    }
    if (event.type === 'delta' && event.assistant_message_id) return;
    if (event.type === 'delta') {
      setCurrent(previous => previous ? {
        ...previous,
        messages: previous.messages.map(message => message.id.startsWith('pending-assistant') ? { ...message, content: message.content + (event.text || '') } : message),
      } : previous);
    }
    if (event.type === 'error') setError(event.message || 'Generation failed.');
    if (event.type === 'done' || event.type === 'error') {
      const id = event.conversation_id || current?.id;
      if (id) void loadConversation(id);
    }
  }, [current?.id, loadConversation]);

  const sendChat = useCallback(async (content: string) => {
    if (!settings?.model || busy) return;
    setBusy(true); setError('');
    const temporaryUser: Message = {
      id: `pending-user-${Date.now()}`, conversation_id: current?.id || '', role: 'user', content, created_at: new Date().toISOString(),
    };
    const temporaryAssistant: Message = {
      ...temporaryUser, id: `pending-assistant-${Date.now()}`, role: 'assistant', content: '', model: settings.model,
    };
    const pending = [...(current?.messages || []), temporaryUser, temporaryAssistant];
    setCurrent(previous => previous ? { ...previous, messages: pending } : {
      id: '', title: content.slice(0, 80), mode: 'chat', created_at: new Date().toISOString(), updated_at: new Date().toISOString(), messages: pending,
    });
    const controller = new AbortController();
    abortRef.current = controller;
    let conversationId = current?.id || null;
    let answer = '';
    try {
      await streamRequest('/chat', { conversation_id: conversationId, content }, event => {
        if (event.type === 'run_start') {
          runIdRef.current = event.run_id || null;
          conversationId = event.conversation_id || conversationId;
          setCurrent(previous => previous ? { ...previous, id: conversationId!, title: previous.id ? previous.title : content.slice(0, 80) } : previous);
        }
        if (event.type === 'delta') {
          answer += event.text || '';
          setCurrent(previous => previous ? {
            ...previous,
            messages: previous.messages.map(message => message.id === temporaryAssistant.id ? { ...message, content: answer } : message),
          } : previous);
        }
        if (event.type === 'error') setError(event.message || 'Generation failed.');
      }, controller.signal);
      if (conversationId) {
        await loadConversation(conversationId);
        setConversations(await api.conversations());
      }
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) showError(reason);
      if (conversationId) await loadConversation(conversationId);
    } finally { setBusy(false); abortRef.current = null; runIdRef.current = null; }
  }, [busy, current, loadConversation, settings?.model, showError]);

  const stop = useCallback(async () => {
    abortRef.current?.abort();
    if (runIdRef.current) await api.cancel(runIdRef.current).catch(() => undefined);
  }, []);

  return {
    settings, setSettings, conversations, current, models, health, reports, setReports,
    busy, setBusy, loading, error, setError, showError, loadConversation, refreshModels,
    newConversation, removeConversation, persistSettings, sendChat, stop, abortRef, runIdRef,
    setConversations, handleEvent,
  };
}
