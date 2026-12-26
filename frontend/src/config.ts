/** Same-origin local development by default; set VITE_API_BASE_URL for Netlify. */
export function apiUrl(path: string): string {
  const configured = import.meta.env.VITE_API_BASE_URL?.trim() || '/api';
  const base = configured.endsWith('/') ? configured.slice(0, -1) : configured;
  return `${base}${path.startsWith('/') ? path : `/${path}`}`;
}
