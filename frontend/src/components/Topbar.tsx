import { ChevronDown, CircleCheck, Cpu, RefreshCw, Settings2 } from 'lucide-react';
import type { ModelInfo, ProviderHealth, ProviderKind } from '../types';

interface Props {
  provider: ProviderKind;
  model: string;
  models: ModelInfo[];
  health: ProviderHealth | null;
  onProvider: (provider: ProviderKind) => void;
  onModel: (model: string) => void;
  onRefresh: () => void;
  onSettings: () => void;
}

export function Topbar({ provider, model, models, health, onProvider, onModel, onRefresh, onSettings }: Props) {
  return <header className="topbar">
    <div className="model-controls">
      <div className="provider-select select-wrap"><Cpu size={15} /><select aria-label="Model provider" value={provider} onChange={event => onProvider(event.target.value as ProviderKind)}><option value="ollama">Ollama</option><option value="lmstudio">LM Studio</option></select><ChevronDown size={13} /></div>
      <div className="model-select select-wrap"><select aria-label="Model" value={model} onChange={event => onModel(event.target.value)}><option value="">Select a model</option>{models.map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select><ChevronDown size={13} /></div>
      <button className="icon-button" title="Refresh models" aria-label="Refresh models" onClick={onRefresh}><RefreshCw size={15} /></button>
    </div>
    <div className="topbar-right">
      <span className={`connection-status ${health?.available ? 'connected' : ''}`} title={health?.detail}>
        {health?.available ? <CircleCheck size={14} /> : <span className="status-dot" />}{health?.available ? 'Model connected' : 'Local inference'}
      </span>
      <button className="icon-button" aria-label="Open settings" onClick={onSettings}><Settings2 size={18} /></button>
    </div>
  </header>;
}
