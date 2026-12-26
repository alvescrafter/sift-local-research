import { ArrowUp, LoaderCircle, Square } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';

interface Props { busy: boolean; placeholder: string; onSend: (text: string) => void; onStop: () => void; disabled?: boolean; label?: string }
export function Composer({ busy, placeholder, onSend, onStop, disabled, label = 'Send message' }: Props) {
  const [text, setText] = useState('');
  const ref = useRef<HTMLTextAreaElement>(null);
  useEffect(() => { if (ref.current) { ref.current.style.height = 'auto'; ref.current.style.height = `${Math.min(ref.current.scrollHeight, 180)}px`; } }, [text]);
  const submit = () => { if (text.trim() && !busy && !disabled) { onSend(text.trim()); setText(''); } };
  return <div className="composer-wrap"><div className="composer">
    <textarea ref={ref} aria-label={label} value={text} disabled={busy} onChange={event => setText(event.target.value)} onKeyDown={event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); submit(); } }} placeholder={placeholder} rows={1} />
    {busy ? <button className="send-button stop" onClick={onStop} aria-label="Stop generation"><Square size={14} fill="currentColor" /></button> : <button className="send-button" disabled={!text.trim() || disabled} onClick={submit} aria-label="Send"><ArrowUp size={19} /> </button>}
  </div><div className="composer-hint"><span>Enter to send · Shift + Enter for a new line</span>{busy && <span><LoaderCircle size={12} className="spin" />Working locally</span>}</div></div>;
}
