// Polite live region for confirmations ("Tournée clôturée") and non-blocking errors.
import { createContext, useCallback, useContext, useMemo, useRef, useState, type ReactNode } from "react";

import { Icon, type IconName } from "./Icon";

type Tone = "good" | "crit" | "info";
interface ToastItem {
  id: number;
  tone: Tone;
  title: string;
  description?: string;
}

const ToastContext = createContext<(toast: Omit<ToastItem, "id">) => void>(() => undefined);

const ICONS: Record<Tone, IconName> = { good: "good", crit: "alert", info: "info" };

export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<ToastItem[]>([]);
  const counter = useRef(0);
  const push = useCallback((toast: Omit<ToastItem, "id">) => {
    counter.current += 1;
    const id = counter.current;
    setItems((current) => [...current.slice(-2), { ...toast, id }]);
    window.setTimeout(() => setItems((current) => current.filter((t) => t.id !== id)), 6000);
  }, []);
  const value = useMemo(() => push, [push]);
  return (
    <ToastContext.Provider value={value}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((t) => (
          <div key={t.id} className="toast">
            <span className={`chip tone-${t.tone === "info" ? "info" : t.tone}`} style={{ padding: 4 }}>
              <Icon name={ICONS[t.tone]} size={16} />
            </span>
            <div>
              <strong>{t.title}</strong>
              {t.description ? <span className="muted">{t.description}</span> : null}
            </div>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast(): (toast: Omit<ToastItem, "id">) => void {
  return useContext(ToastContext);
}
