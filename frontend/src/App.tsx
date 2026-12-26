import { useEffect, useReducer, useState } from 'react';
import { Toast } from './components/Feedback';
import { SettingsModal } from './components/SettingsModal';
import { Sidebar } from './components/Sidebar';
import { Topbar } from './components/Topbar';
import { ChatView } from './features/chat/ChatView';
import { initialResearchState, researchReducer } from './features/research/researchState';
import { ResearchView } from './features/research/ResearchView';
import { SourcePanel } from './features/research/SourcePanel';
import { useWorkspace } from './hooks/useWorkspace';
import { api, streamRequest } from './api';
import type { Mode, ResearchMode, ResearchReport, Source } from './types';

export default function App() {
  const workspace = useWorkspace();
  const { settings, current, reports, busy, loading, error } = workspace;
  const [mode, setMode] = useState<Mode>('chat');
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [research, dispatch] = useReducer(researchReducer, initialResearchState);
  const [question, setQuestion] = useState('');
  const [queries, setQueries] = useState<string[]>([]);
  const [researchMode, setResearchMode] = useState<ResearchMode>('research');
  const [planning, setPlanning] = useState(false);
  const [selectedSource, setSelectedSource] = useState<Source | null>(null);

  useEffect(() => { if (current) setMode(current.mode); }, [current?.id, current?.mode]);
  useEffect(() => { if (settings) setResearchMode(settings.research_mode); }, [settings?.research_mode]);

  const changeMode = (next: Mode) => {
    setMode(next);
    if (current && current.mode !== next) workspace.newConversation(next);
  };
  const selectConversation = (id: string) => {
    if (busy) return;
    dispatch({ type: 'reset' });
    setQuestion(''); setQueries([]); setSelectedSource(null);
    void workspace.loadConversation(id);
  };
  const newConversation = (next: Mode) => {
    dispatch({ type: 'reset' }); setQuestion(''); setQueries([]); setSelectedSource(null);
    void workspace.newConversation(next); setMode(next);
  };
  const createPlan = async (text = question) => {
    if (!settings || !text.trim()) return;
    setPlanning(true); workspace.setError('');
    setQuestion(text);
    try {
      const plan = await api.plan(text, researchMode);
      setQueries(plan.queries); setResearchMode(plan.mode);
      if (plan.planning_notice) workspace.setError(plan.planning_notice);
    } catch (reason) { workspace.showError(reason); } finally { setPlanning(false); }
  };
  const submitResearchQuestion = async (text: string) => {
    // Every new question gets a fresh, editable plan. The planner's Start button
    // is the only path that executes an existing plan.
    await createPlan(text);
  };
  const runResearch = async (text = question, plan = queries) => {
    if (!settings || busy || !text.trim() || !plan.some(query => query.trim())) return;
    workspace.setBusy(true); workspace.setError(''); setSelectedSource(null); setQuestion(text);
    dispatch({ type: 'reset' });
    let conversationId = current?.id || null;
    let runId: string | null = null;
    try {
      await streamRequest('/research', {
        conversation_id: conversationId, question: text, queries: plan.filter(query => query.trim()), mode: researchMode,
      }, event => {
        dispatch(event);
        if (event.type === 'run_start') {
          runId = event.run_id || null;
          workspace.runIdRef.current = runId;
          conversationId = event.conversation_id || conversationId;
        }
        if (event.type === 'error') workspace.setError(event.message || 'Research failed.');
      });
      if (conversationId) {
        await workspace.loadConversation(conversationId);
        workspace.setConversations(await api.conversations());
      }
    } catch (reason) {
      if (!(reason instanceof DOMException && reason.name === 'AbortError')) workspace.showError(reason);
      if (runId) {
        try { workspace.setReports(await api.reports(conversationId!)); } catch { /* Preserve the original failure. */ }
      }
    } finally { workspace.setBusy(false); workspace.runIdRef.current = null; }
  };
  const showReport = (report: ResearchReport) => {
    setQuestion(report.question); setQueries(report.queries); setResearchMode(report.mode);
    dispatch({ type: 'done', run_id: report.id, status: report.status, content: report.answer, sources: report.sources, passages: report.passages, warnings: report.warnings });
  };
  const stop = () => { void workspace.stop(); };
  const saveSettings = async (updated: typeof settings) => {
    if (!updated) throw new Error('Settings are not loaded.');
    const saved = await workspace.persistSettings(updated);
    // The model probe may choose a fallback locally; persist it so the backend
    // never receives a model from a different provider.
    void workspace.refreshModels(updated.provider);
    return saved;
  };

  if (loading || !settings) return <div className="app-loading"><span className="brand-mark">S</span><h1>Preparing your workspace</h1><p>Connecting to local services…</p>{error && <Toast message={error} onClose={() => workspace.setError('')} />}</div>;
  return <div className="app-shell">
    <Sidebar conversations={workspace.conversations} currentId={current?.id} mode={mode} busy={busy} onMode={changeMode} onNew={newConversation} onSelect={selectConversation} onDelete={id => void workspace.removeConversation(id)} onSettings={() => setSettingsOpen(true)} onStop={stop} />
    <main className="main-area">
      <Topbar provider={settings.provider} model={settings.model} models={workspace.models} health={workspace.health} onProvider={provider => void workspace.persistSettings({ ...settings, provider, model: '' }).catch(() => undefined)} onModel={model => void workspace.persistSettings({ ...settings, model }).catch(() => undefined)} onRefresh={() => void workspace.refreshModels(settings.provider)} onSettings={() => setSettingsOpen(true)} />
      {mode === 'chat' ? <ChatView messages={current?.messages || []} busy={busy} modelReady={Boolean(settings.model)} onSend={text => void workspace.sendChat(text)} onStop={stop} /> : <ResearchView state={research} reports={reports} planning={planning} busy={busy} modelReady={Boolean(settings.model)} question={question} queries={queries} mode={researchMode} onPlan={() => void createPlan()} onStart={() => void runResearch()} onQueries={setQueries} onMode={setResearchMode} onFollowUp={text => void submitResearchQuestion(text)} onStop={stop} onCitation={setSelectedSource} onReport={showReport} onNew={() => newConversation('research')} />}
    </main>
    {mode === 'research' && <SourcePanel sources={research.sources} passages={research.passages} selected={selectedSource} onSelect={setSelectedSource} />}
    {settingsOpen && <SettingsModal settings={settings} onSave={saveSettings} onClose={() => setSettingsOpen(false)} onSaved={() => void workspace.refreshModels(settings.provider)} />}
    {error && <Toast message={error} onClose={() => workspace.setError('')} />}
  </div>;
}
