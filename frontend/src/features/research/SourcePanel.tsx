import { AlertTriangle, ChevronRight, ExternalLink, FileText, X } from 'lucide-react';
import type { Passage, Source } from '../../types';

interface Props { sources: Source[]; passages: Passage[]; selected: Source | null; onSelect: (source: Source | null) => void }
export function SourcePanel({ sources, passages, selected, onSelect }: Props) {
  return <aside className="source-panel">
    <div className="source-panel-header"><div><span className="eyebrow">EVIDENCE</span><h2>{selected ? selected.id : 'Sources'} <span>{selected ? '' : sources.filter(source => source.status !== 'failed').length}</span></h2></div>{selected && <button className="icon-button" onClick={() => onSelect(null)} aria-label="Close source inspector"><X size={17} /></button>}</div>
    {selected ? <div className="source-inspector">
      <a href={selected.url} className="source-external" target="_blank" rel="noreferrer noopener"><ExternalLink size={14} />Open original page</a>
      <h3>{selected.title}</h3><div className="source-domain">{selected.domain}</div>
      <div className="inspector-note"><FileText size={15} /><p>These are the exact passages supplied to the model for this source.</p></div>
      {passages.filter(passage => passage.source_id === selected.id).map(passage => <details className="passage" key={passage.id} open><summary>{passage.id}<span>Relevance {passage.score.toFixed(1)}</span></summary><p>{passage.text}</p></details>)}
      {!passages.some(passage => passage.source_id === selected.id) && <p className="muted">No passages from this source were selected for the final answer.</p>}
      <button className="button secondary full-width" onClick={() => onSelect(null)}>Back to all sources</button>
    </div> : <div className="source-list">
      {sources.map(source => <button className={`source-card ${source.status}`} key={source.id} onClick={() => onSelect(source)}>
        <div className="source-card-top"><span className="source-id">{source.id}</span>{source.status === 'failed' ? <AlertTriangle size={14} /> : <ChevronRight size={15} />}</div>
        <h3>{source.title}</h3><div className="source-domain">{source.domain}</div>
        {source.error ? <p className="source-error">{source.error}</p> : <span className="source-status">{source.status === 'cached' ? 'Retrieved from cache' : 'Evidence retrieved'}</span>}
      </button>)}
      {!sources.length && <div className="sources-empty"><FileText size={28} strokeWidth={1.3} /><h3>Evidence, not just links.</h3><p>Sources will appear here as Sift reads them. Select one to inspect the exact passages used in your answer.</p></div>}
    </div>}
  </aside>;
}
