import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Markdown } from './Markdown';
import type { Source } from '../types';

const sources: Source[] = [{ id: 'S1', run_id: 'r', url: 'https://example.com', canonical_url: 'https://example.com/', title: 'Official source', domain: 'example.com', status: 'fetched' }];

describe('safe evidence rendering', () => {
  it('links only registered citations and opens their inspector', async () => {
    const onCitation = vi.fn();
    render(<Markdown content="Supported [S1], unsupported [S99]." sources={sources} onCitation={onCitation} />);
    await userEvent.click(screen.getByRole('button', { name: 'S1' }));
    expect(onCitation).toHaveBeenCalledWith(sources[0]);
    expect(screen.queryByRole('button', { name: '[S99]' })).not.toBeInTheDocument();
    expect(screen.getByText('[S99]')).toHaveClass('invalid');
  });

  it('does not render raw HTML or unsafe link protocols', () => {
    const { container } = render(<Markdown content={'<img src=x onerror=alert(1)>\n\n[bad](javascript:alert(1))\n\n[safe](https://example.com)'} sources={sources} />);
    expect(container.querySelector('img')).not.toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'bad' })).not.toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'safe' })).toHaveAttribute('rel', 'noreferrer noopener');
  });
});
