import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { QueryPlanner } from './QueryPlanner';

describe('query planner', () => {
  it('edits and removes initial queries before execution', async () => {
    const onQueries = vi.fn();
    const onStart = vi.fn();
    render(<QueryPlanner queries={['first query', 'second query']} mode="research" planning={false} busy={false} onQueries={onQueries} onMode={vi.fn()} onPlan={vi.fn()} onStart={onStart} />);
    await userEvent.click(screen.getByRole('button', { name: 'Remove query 2' }));
    expect(onQueries).toHaveBeenCalledWith(['first query']);
    await userEvent.click(screen.getByRole('button', { name: 'Start research' }));
    expect(onStart).toHaveBeenCalledOnce();
  });
});
