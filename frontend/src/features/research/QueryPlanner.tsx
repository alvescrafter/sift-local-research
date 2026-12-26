import { Check, LoaderCircle, Plus, Search, Trash2 } from 'lucide-react';
import type { ResearchMode } from '../../types';

interface Props {
  queries: string[]; mode: ResearchMode; planning: boolean; busy: boolean;
  onQueries: (queries: string[]) => void; onMode: (mode: ResearchMode) => void; onPlan: () => void; onStart: () => void;
}
export function QueryPlanner({ queries, mode, planning, busy, onQueries, onMode, onPlan, onStart }: Props) {
  const update = (index: number, value: string) => onQueries(queries.map((query, i) => i === index ? value : query));
  return <div className="query-planner">
    <div className="planner-heading"><div><span className="eyebrow">RESEARCH PLAN</span><h2>Choose what to investigate</h2></div><Search size={22} /></div>
    <p className="muted">Sift searches broadly, reads selectively, and cites only the evidence it retrieves.</p>
    <div className="mode-cards">{(['fast', 'research', 'deep'] as ResearchMode[]).map(item => <button key={item} className={`mode-card ${mode === item ? 'active' : ''}`} onClick={() => onMode(item)} disabled={busy}>
      <span>{item === 'fast' ? 'Fast' : item === 'research' ? 'Research' : 'Deep'}</span><small>{item === 'fast' ? '3 pages · 1 round' : item === 'research' ? '8 pages · 2 rounds' : '12 pages · 3 rounds'}</small>{mode === item && <Check size={14} />}
    </button>)}</div>
    <div className="query-list">{queries.map((query, index) => <div className="query-row" key={index}><span>{index + 1}</span><input aria-label={`Search query ${index + 1}`} value={query} onChange={event => update(index, event.target.value)} disabled={busy} /><button className="icon-button" disabled={busy || queries.length <= 1} aria-label={`Remove query ${index + 1}`} onClick={() => onQueries(queries.filter((_, i) => i !== index))}><Trash2 size={14} /></button></div>)}</div>
    <button className="add-query" disabled={busy || queries.length >= 12} onClick={() => onQueries([...queries, ''])}><Plus size={14} />Add a query</button>
    <div className="planner-actions"><button className="button secondary" disabled={busy || planning} onClick={onPlan}>{planning && <LoaderCircle size={14} className="spin" />}Regenerate plan</button><button className="button primary" onClick={onStart} disabled={busy || !queries.some(query => query.trim())}><Search size={15} />Start research</button></div>
  </div>;
}
