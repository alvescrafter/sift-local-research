import { Braces, MessageCircle, ShieldCheck, Sparkles } from 'lucide-react';
import { Composer } from '../../components/Composer';
import type { Message } from '../../types';
import { MessageView } from './MessageView';

interface Props { messages: Message[]; busy: boolean; modelReady: boolean; onSend: (text: string) => void; onStop: () => void }
export function ChatView({ messages, busy, modelReady, onSend, onStop }: Props) {
  return <section className="workspace-content chat-view">
    <div className="chat-scroll">
      {!messages.length ? <div className="welcome">
        <div className="welcome-icon"><MessageCircle size={28} strokeWidth={1.6} /></div>
        <div className="eyebrow">YOUR LOCAL AI WORKSPACE</div>
        <h1>A quieter way to think.</h1>
        <p>Chat with your own models, on your own machine.<br />No account. No usage meter. Just a good conversation.</p>
        <div className="feature-row"><span><Braces size={15} />Ollama & LM Studio</span><span><ShieldCheck size={15} />Private by design</span><span><Sparkles size={15} />Streaming responses</span></div>
      </div> : <div className="message-list">{messages.map(message => <MessageView key={message.id} message={message} />)}</div>}
    </div>
    <Composer busy={busy} disabled={!modelReady} placeholder={modelReady ? 'Ask anything, or think out loud…' : 'Select an available model to begin…'} onSend={onSend} onStop={onStop} />
  </section>;
}
