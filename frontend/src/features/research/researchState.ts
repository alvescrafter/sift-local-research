import type { Source } from '../../types';
import type { StreamEvent } from '../../types';

export interface ResearchState {
  runId: string | null;
  stage: string;
  message: string;
  answer: string;
  queries: string[];
  sources: Source[];
  passages: import('../../types').Passage[];
  warnings: string[];
  status: 'idle' | 'running' | 'complete' | 'cancelled' | 'no_evidence' | 'error';
  round: number;
  completed: number;
  total: number;
}

export const initialResearchState: ResearchState = {
  runId: null, stage: 'idle', message: '', answer: '', queries: [], sources: [], passages: [],
  warnings: [], status: 'idle', round: 0, completed: 0, total: 0,
};

export function researchReducer(state: ResearchState, event: StreamEvent): ResearchState {
  switch (event.type) {
    case 'reset': return initialResearchState;
    case 'run_start': return { ...initialResearchState, runId: event.run_id || null, status: 'running' };
    case 'status': return {
      ...state, stage: event.stage || state.stage, message: event.message || '',
      round: event.round ?? state.round, completed: event.completed ?? state.completed, total: event.total ?? state.total,
    };
    case 'queries': return {
      ...state,
      queries: [...new Set([...state.queries, ...(event.queries || [])])],
    };
    case 'source': return {
      ...state,
      sources: event.source ? [...state.sources.filter(item => item.id !== event.source?.id), event.source] : state.sources,
    };
    case 'delta': return { ...state, answer: state.answer + (event.text || '') };
    case 'no_evidence': return { ...state, answer: event.message || '', sources: event.sources || state.sources };
    case 'error': return {
      ...state, status: 'error', warnings: [...state.warnings, event.message || 'An unexpected error occurred.'],
    };
    case 'done': return {
      ...state, status: (event.status as ResearchState['status']) || 'complete', answer: event.content ?? state.answer,
      sources: event.sources || state.sources, passages: event.passages || state.passages,
      warnings: event.warnings || state.warnings,
    };
    default: return state;
  }
}
