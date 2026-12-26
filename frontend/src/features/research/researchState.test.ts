import { describe, expect, it } from 'vitest';
import { initialResearchState, researchReducer } from './researchState';
import type { Source } from '../../types';

const source: Source = { id: 'S1', run_id: 'r1', url: 'https://example.com', canonical_url: 'https://example.com/', title: 'Evidence', domain: 'example.com', status: 'fetched' };

describe('research streamed event state', () => {
  it('accumulates tokens, sources, queries, and exact passages', () => {
    let state = researchReducer(initialResearchState, { type: 'run_start', run_id: 'r1' });
    state = researchReducer(state, { type: 'status', stage: 'searching', message: 'Searching...' });
    state = researchReducer(state, { type: 'queries', queries: ['first', 'second'] });
    state = researchReducer(state, { type: 'source', source });
    state = researchReducer(state, { type: 'delta', text: 'Answer ' });
    state = researchReducer(state, { type: 'delta', text: '[S1]' });
    state = researchReducer(state, { type: 'queries', queries: ['second', 'follow up'] });
    expect(state.answer).toBe('Answer [S1]');
    expect(state.sources).toEqual([source]);
    expect(state.queries).toEqual(['first', 'second', 'follow up']);
    expect(state.status).toBe('running');
  });

  it('does not turn an invalid citation into a source', () => {
    const state = researchReducer(initialResearchState, { type: 'done', run_id: 'r1', status: 'complete', content: 'Unsupported [S99]', sources: [], passages: [], warnings: ['Invalid citation [S99]'] });
    expect(state.sources).toEqual([]);
    expect(state.warnings).toContain('Invalid citation [S99]');
  });

  it('resets stale state between research questions', () => {
    const state = researchReducer({ ...initialResearchState, answer: 'Old answer', sources: [source] }, { type: 'reset' });
    expect(state).toEqual(initialResearchState);
  });
});
