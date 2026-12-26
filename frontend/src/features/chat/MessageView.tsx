import { Bot, User } from 'lucide-react';
import type { Message } from '../../types';
import { Markdown } from '../../components/Markdown';

export function MessageView({ message }: { message: Message }) {
  return <article className={`message ${message.role}`}>
    <div className="message-avatar">{message.role === 'user' ? <User size={15} /> : <Bot size={16} />}</div>
    <div className="message-content"><div className="message-meta">{message.role === 'user' ? 'You' : message.model || 'Assistant'}</div>
      {message.role === 'assistant' ? <Markdown content={message.content || '…'} /> : <p className="user-text">{message.content}</p>}
    </div>
  </article>;
}
