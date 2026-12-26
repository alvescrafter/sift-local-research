import { Check, Circle, LoaderCircle, Search } from 'lucide-react';

const steps = [
  { id: 'searching', label: 'Searching the web' },
  { id: 'reading', label: 'Reading selected pages' },
  { id: 'selecting', label: 'Selecting evidence' },
  { id: 'synthesizing', label: 'Writing your answer' },
];
export function ResearchProgress({ stage, message, queries, sources, completed, total, status }: { stage: string; message: string; queries: string[]; sources: number; completed: number; total: number; status: string }) {
  const active = stage === 'reviewing' ? 'reading' : stage;
  const currentIndex = steps.findIndex(step => step.id === active);
  return <div className="research-progress" aria-live="polite">
    <div className="progress-header"><span className="eyebrow">LIVE RESEARCH</span><span className="run-badge">{status === 'running' ? <LoaderCircle size={12} className="spin" /> : <Check size={12} />}{status === 'running' ? 'In progress' : status.replace('_', ' ')}</span></div>
    <div className="progress-steps">{steps.map((step, index) => <div key={step.id} className={`progress-step ${index < currentIndex || status === 'complete' ? 'done' : index === currentIndex ? 'active' : ''}`}>
      {index < currentIndex || status === 'complete' ? <Check size={13} /> : index === currentIndex && status === 'running' ? <LoaderCircle size={13} className="spin" /> : <Circle size={10} />}<span>{step.label}</span>{step.id === 'reading' && total > 0 && <small>{completed}/{total}</small>}
    </div>)}</div>
    <p className="progress-message">{message}</p>
    <div className="research-stats"><span><Search size={13} />{queries.length} {queries.length === 1 ? 'query' : 'queries'}</span><span>{sources} sources retrieved</span></div>
  </div>;
}
