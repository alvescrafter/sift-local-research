import { expect, test } from '@playwright/test';

const settings = {
  provider: 'ollama', ollama_base_url: 'http://127.0.0.1:11434', lmstudio_base_url: 'http://127.0.0.1:1234',
  model: 'qwen3.5:9b', research_model: '', temperature: 0.2, max_tokens: 1800, context_limit: 16384, disable_reasoning: false,
  searxng_url: 'http://127.0.0.1:8080', search_providers: ['searxng'], research_mode: 'research',
  max_queries: null, max_pages: null, max_rounds: null, request_timeout: 25, cache_ttl_seconds: 3600,
  include_domains: [], exclude_domains: [], date_from: null, date_to: null, evidence_token_budget: 7000,
};
const source = { id: 'S1', run_id: 'run-1', url: 'https://docs.python.org/3/library/asyncio-task.html', canonical_url: 'https://docs.python.org/3/library/asyncio-task.html', title: 'Python TaskGroup documentation', domain: 'docs.python.org', status: 'fetched' };
const passage = { id: 'S1-p1', source_id: 'S1', text: 'TaskGroup combines the results of its child tasks into an ExceptionGroup when more than one child fails.', position: 0, score: 5.2 };
const report = { id: 'run-1', conversation_id: 'conversation-1', question: 'How do TaskGroups handle failures?', answer: 'Failures are grouped for structured handling [S1].', mode: 'research', status: 'complete', queries: ['Python TaskGroup failures'], sources: [source], passages: [passage], warnings: [], settings, created_at: new Date().toISOString(), completed_at: new Date().toISOString() };

function event(data: object) { return `event: ${data.type}\ndata: ${JSON.stringify(data)}\n\n`; }

test('chat streams through the typed event client', async ({ page }) => {
  await page.route('**/api/settings', route => route.fulfill({ json: settings }));
  await page.route('**/api/providers/ollama/**', route => route.fulfill({ json: route.request().url().endsWith('health') ? { provider: 'ollama', available: true, base_url: settings.ollama_base_url, detail: 'Connected' } : [{ id: 'qwen3.5:9b', name: 'qwen3.5:9b', provider: 'ollama' }] }));
  await page.route('**/api/conversations', route => route.fulfill({ json: [] }));
  await page.route('**/api/chat', route => route.fulfill({ contentType: 'text/event-stream', body: event({ type: 'run_start', run_id: 'chat-1', conversation_id: 'chat-1' }) + event({ type: 'delta', text: 'A streamed answer.' }) + event({ type: 'done', status: 'complete', content: 'A streamed answer.' }) }));
  await page.route('**/api/conversations/chat-1', route => route.fulfill({ json: { id: 'chat-1', title: 'Test chat', mode: 'chat', created_at: new Date().toISOString(), updated_at: new Date().toISOString(), messages: [{ id: 'u1', conversation_id: 'chat-1', role: 'user', content: 'Hello', created_at: new Date().toISOString() }, { id: 'a1', conversation_id: 'chat-1', role: 'assistant', content: 'A streamed answer.', created_at: new Date().toISOString() }] } }));
  await page.goto('/');
  await page.getByRole('textbox', { name: 'Send message' }).fill('Hello');
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(page.getByText('A streamed answer.')).toBeVisible();
});

test('research shows verified citations and exact source passages', async ({ page }) => {
  await page.route('**/api/settings', route => route.fulfill({ json: settings }));
  await page.route('**/api/providers/ollama/**', route => route.fulfill({ json: route.request().url().endsWith('health') ? { provider: 'ollama', available: true, base_url: settings.ollama_base_url, detail: 'Connected' } : [{ id: 'qwen3.5:9b', name: 'qwen3.5:9b', provider: 'ollama' }] }));
  await page.route('**/api/conversations', route => route.fulfill({ json: [] }));
  await page.route('**/api/conversations/conversation-1', route => route.fulfill({ json: { id: 'conversation-1', title: 'TaskGroup research', mode: 'research', created_at: new Date().toISOString(), updated_at: new Date().toISOString(), messages: [] } }));
  await page.route('**/api/conversations/conversation-1/research', route => route.fulfill({ json: [report] }));
  await page.route('**/api/research/plan', route => route.fulfill({ json: { queries: ['Python TaskGroup failures'], mode: 'research', max_pages: 8, max_rounds: 2, planning_notice: null } }));
  await page.route('**/api/research', route => route.fulfill({ contentType: 'text/event-stream', body: event({ type: 'run_start', run_id: 'run-1', conversation_id: 'conversation-1' }) + event({ type: 'status', stage: 'searching', message: 'Searching round 1/2...' }) + event({ type: 'queries', queries: ['Python TaskGroup failures'] }) + event({ type: 'source', source }) + event({ type: 'status', stage: 'synthesizing', message: 'Writing an evidence-based answer...' }) + event({ type: 'delta', text: 'Failures are grouped for structured handling [S1].' }) + event({ type: 'done', run_id: 'run-1', status: 'complete', content: report.answer, sources: [source], passages: [passage], warnings: [] }) }));
  await page.goto('/');
  await page.getByRole('button', { name: 'Research', exact: true }).click();
  await page.getByRole('textbox', { name: 'Research question' }).fill('How do TaskGroups handle failures?');
  await page.getByRole('button', { name: 'Send', exact: true }).click();
  await expect(page.getByRole('textbox', { name: 'Search query 1' })).toHaveValue('Python TaskGroup failures');
  await page.getByRole('button', { name: 'Start research' }).click();
  await expect(page.getByText('Failures are grouped for structured handling')).toBeVisible();
  await page.getByRole('button', { name: 'S1', exact: true }).click();
  await expect(page.getByText(passage.text)).toBeVisible();
  await expect(page.getByRole('link', { name: 'Export Markdown' })).toHaveAttribute('href', '/api/research/run-1/export.md');
});
