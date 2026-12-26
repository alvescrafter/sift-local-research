import { AlertCircle, CheckCircle2, X } from 'lucide-react';

export function Toast({ message, onClose }: { message: string; onClose: () => void }) {
  return <div className="toast" role="alert"><AlertCircle size={18} /><span>{message}</span><button aria-label="Dismiss notification" className="icon-button" onClick={onClose}><X size={16} /></button></div>;
}

export function Notice({ children, tone = 'info' }: { children: React.ReactNode; tone?: 'info' | 'success' | 'warning' }) {
  return <div className={`notice ${tone}`}>{tone === 'success' ? <CheckCircle2 size={17} /> : <AlertCircle size={17} />}<span>{children}</span></div>;
}
