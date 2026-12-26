import type { ReactNode } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import type { Source } from '../types';

interface Props { content: string; sources?: Source[]; onCitation?: (source: Source) => void }

export function Markdown({ content, sources = [], onCitation }: Props) {
  const sourceMap = new Map(sources.map(source => [source.id, source]));
  const renderText = (text: string): ReactNode => {
    const pieces = text.split(/(\[S\d+\])/g);
    return pieces.map((piece, index) => {
      const id = piece.match(/^\[(S\d+)\]$/)?.[1];
      const source = id ? sourceMap.get(id) : undefined;
      if (source && onCitation) return <button className="citation" key={`${piece}-${index}`} onClick={() => onCitation(source)} title={`${source.title} — ${source.domain}`}>{source.id}</button>;
      if (id) return <span className="citation invalid" title="This citation was not verified by the research backend" key={`${piece}-${index}`}>{piece}</span>;
      return piece;
    });
  };
  const childrenText = (children: ReactNode): ReactNode => {
    if (typeof children === 'string') return renderText(children);
    if (Array.isArray(children)) return children.map((child, index) => <span key={index}>{childrenText(child)}</span>);
    return children;
  };
  return <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]} skipHtml components={{
    p: ({ children }) => <p>{childrenText(children)}</p>,
    li: ({ children }) => <li>{childrenText(children)}</li>,
    h1: ({ children }) => <h2>{childrenText(children)}</h2>,
    h2: ({ children }) => <h2>{childrenText(children)}</h2>,
    h3: ({ children }) => <h3>{childrenText(children)}</h3>,
    a: ({ href, children }) => {
      const safe = href && /^(https?:\/\/|#|\/)/i.test(href);
      return safe ? <a href={href} target={href.startsWith('http') ? '_blank' : undefined} rel="noreferrer noopener">{children}</a> : <span>{children}</span>;
    },
  }}>{content}</ReactMarkdown></div>;
}
