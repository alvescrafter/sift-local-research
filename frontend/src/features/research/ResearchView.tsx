import { AlertCircle, BookOpenCheck, Download, FlaskConical, RotateCcw } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Composer } from '../../components/Composer';
import { Markdown } from '../../components/Markdown';
import { apiUrl } from '../../config';
import type { ResearchMode, ResearchReport, Source } from '../../types';
import { QueryPlanner } from './QueryPlanner';
import { ResearchProgress } from './ResearchProgress';
import type { ResearchState } from './researchState';

interface Props {
  state: ResearchState; reports: ResearchReport[]; planning: boolean; busy: boolean; modelReady: boolean;
  question: string; queries: string[]; mode: ResearchMode;
  onPlan: () => void; onStart: () => void;
  onQueries: (queries: string[]) => void; onMode: (mode: ResearchMode) => void;
  onFollowUp: (text: string) => void; onStop: () => void; onCitation: (source: Source) => void;
  onReport: (report: ResearchReport) => void; onNew: () => void;
}
export function ResearchView({ state, reports, planning, busy, modelReady, question, queries, mode, onPlan, onStart, onQueries, onMode, onFollowUp, onStop, onCitation, onReport, onNew }: Props) {
  const [showHistory, setShowHistory] = useState(true);
  const latest = useMemo(() => reports.find(report => report.id === state.runId), [reports, state.runId]);
  const completed = ['complete', 'cancelled', 'no_evidence', 'error'].includes(state.status);
  return <section className="workspace-content research-view"><div className="research-scroll">
    {!state.answer && !busy && !question && <div className="research-welcome"><div className="welcome-icon research"><BookOpenCheck size={28} strokeWidth={1.6} /></div><div className="eyebrow">RESEARCH WITH RECEIPTS</div><h1>Go beyond the first answer.</h1><p>Ask a question. Shape the search. Inspect the evidence.<br />Your local model synthesizes what Sift finds on the web.</p><div className="research-principles"><span><b>01</b>Search broadly</span><span><b>02</b>Read selectively</span><span><b>03</b>Cite precisely</span></div></div>}
    {!state.answer && !busy && question && <QueryPlanner queries={queries} mode={mode} planning={planning} busy={busy} onQueries={onQueries} onMode={onMode} onPlan={onPlan} onStart={onStart} />}
    {(busy || state.answer || state.status === 'error') && <div className="research-answer">
      <div className="answer-question"><span>YOUR QUESTION</span><h1>{question}</h1></div>
      <ResearchProgress stage={state.stage} message={state.message} queries={state.queries} sources={state.sources.length} completed={state.completed} total={state.total} status={state.status} />
      {state.answer && <div className="answer-body"><Markdown content={state.answer} sources={state.sources} onCitation={onCitation} /></div>}
      {state.warnings.map((warning, index) => <div className="research-warning" key={index}><AlertCircle size={15} />{warning}</div>)}
      {completed && <div className="answer-actions"><button className="button secondary" onClick={onNew}><RotateCcw size={14} />New research</button>{latest && <a className="button secondary" href={apiUrl(`/research/${latest.id}/export.md`)} download><Download size={14} />Export Markdown</a>}</div>}
    </div>}
    {!busy && !question && reports.length > 0 && <div className="report-history"><button className="history-toggle" onClick={() => setShowHistory(!showHistory)}><FlaskConical size={15} />Saved reports in this conversation <span>{reports.length}</span></button>{showHistory && reports.map(report => <button className="saved-report" key={report.id} onClick={() => onReport(report)}><span>{report.question}</span><small>{report.status} · {report.sources.filter(source => source.status !== 'failed').length} sources</small></button>)}</div>}
  </div>{(!question || completed) && <Composer busy={busy} disabled={!modelReady} label="Research question" placeholder={modelReady ? 'Ask a new research question…' : 'Select an available model to begin…'} onSend={text => onFollowUp(text)} onStop={onStop} />}</section>;
}
