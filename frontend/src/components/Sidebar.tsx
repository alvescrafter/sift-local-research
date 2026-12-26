import { BookOpen, MessageSquare, Plus, Search, Settings, Square, Trash2 } from 'lucide-react';
import { useState } from 'react';
import type { Conversation, Mode } from '../types';

interface Props {
  conversations: Conversation[];
  currentId?: string;
  mode: Mode;
  busy: boolean;
  onMode: (mode: Mode) => void;
  onNew: (mode: Mode) => void;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onSettings: () => void;
  onStop: () => void;
}

export function Sidebar({ conversations, currentId, mode, busy, onMode, onNew, onSelect, onDelete, onSettings, onStop }: Props) {
  const [filter, setFilter] = useState('');
  const visible = conversations.filter(item => item.title.toLowerCase().includes(filter.toLowerCase()));
  return <aside className="sidebar">
    <div className="brand"><span className="brand-mark"><BookOpen size={19} strokeWidth={2.2} /></span><span>Sift</span><span className="local-label">LOCAL</span></div>
    <button className="new-button" onClick={() => onNew(mode)}><Plus size={17} />New {mode === 'chat' ? 'conversation' : 'research'}</button>
    <div className="mode-switch" aria-label="Workspace mode">
      <button className={mode === 'chat' ? 'active' : ''} onClick={() => onMode('chat')}><MessageSquare size={15} />Chat</button>
      <button className={mode === 'research' ? 'active' : ''} onClick={() => onMode('research')}><Search size={15} />Research</button>
    </div>
    <label className="conversation-search"><Search size={14} /><input aria-label="Search conversations" placeholder="Find a conversation" value={filter} onChange={event => setFilter(event.target.value)} /></label>
    <div className="section-label">Recent</div>
    <nav className="conversation-list" aria-label="Conversations">
      {visible.map(item => <div className={`conversation-item ${currentId === item.id ? 'selected' : ''}`} key={item.id}>
        <button className="conversation-select" onClick={() => onSelect(item.id)} title={item.title}>
          {item.mode === 'research' ? <Search size={14} /> : <MessageSquare size={14} />}<span>{item.title}</span>
        </button>
        <button className="icon-button delete-conversation" aria-label={`Delete ${item.title}`} onClick={() => { if (window.confirm('Delete this conversation and its research reports?')) onDelete(item.id); }}><Trash2 size={13} /></button>
      </div>)}
      {!visible.length && <div className="empty-list">No conversations yet.<br />Your work stays on this device.</div>}
    </nav>
    <div className="sidebar-footer">
      {busy && <button className="stop-sidebar" onClick={onStop}><Square size={13} fill="currentColor" />Stop generation</button>}
      <button className="settings-link" onClick={onSettings}><Settings size={17} /><span>Settings</span><span className="shortcut">Local only</span></button>
      <div className="privacy-note"><span className="status-dot" />Your conversations never leave this app.</div>
    </div>
  </aside>;
}
