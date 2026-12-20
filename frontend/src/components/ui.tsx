// Small building blocks shared by every page.
import { useId, useRef, type KeyboardEvent, type ReactNode } from "react";

import { ApiError } from "../lib/api";
import { fmtInt } from "../lib/format";
import type { ClaimStatus, ParcelStatus, Rag, RunStatus } from "../lib/types";
import { Icon, type IconName } from "./Icon";

type Tone = "good" | "warn" | "crit" | "neutral" | "info";

export function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(" ");
}

interface ButtonProps {
  children: ReactNode;
  variant?: "primary" | "secondary" | "ghost" | "danger";
  size?: "md" | "sm";
  icon?: IconName;
  type?: "button" | "submit";
  disabled?: boolean;
  busy?: boolean;
  onClick?: () => void;
  form?: string;
  className?: string;
}

export function Button({ children, variant = "secondary", size = "md", icon, type = "button", disabled, busy, onClick, form, className }: ButtonProps) {
  return (
    <button
      type={type}
      form={form}
      className={cx("btn", `btn-${variant}`, size === "sm" && "btn-sm", className)}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      onClick={onClick}
    >
      {icon ? <Icon name={icon} size={size === "sm" ? 16 : 18} /> : null}
      {busy ? "Patientez…" : children}
    </button>
  );
}

export function LinkButton({ href, children, icon, variant = "secondary", download }: { href: string; children: ReactNode; icon?: IconName; variant?: "primary" | "secondary" | "ghost"; download?: boolean }) {
  return (
    <a className={cx("btn", `btn-${variant}`)} href={href} download={download || undefined}>
      {icon ? <Icon name={icon} size={18} /> : null}
      {children}
    </a>
  );
}

export function IconButton({ icon, label, onClick, pressed }: { icon: IconName; label: string; onClick: () => void; pressed?: boolean }) {
  return (
    <button type="button" className="icon-btn" aria-label={label} title={label} aria-pressed={pressed} onClick={onClick}>
      <Icon name={icon} size={20} />
    </button>
  );
}

export function Chip({ tone, icon, children, title }: { tone: Tone; icon?: IconName; children: ReactNode; title?: string }) {
  return (
    <span className={`chip tone-${tone}`} title={title}>
      {icon ? <Icon name={icon} size={14} /> : null}
      {children}
    </span>
  );
}

const RAG_DISPLAY: Record<Rag, { tone: Tone; icon: IconName; label: string; title?: string }> = {
  GREEN: { tone: "good", icon: "good", label: "Bon" },
  YELLOW: { tone: "warn", icon: "alert", label: "À surveiller" },
  RED: { tone: "crit", icon: "critical", label: "Critique" },
  INSUFFICIENT: { tone: "neutral", icon: "neutral", label: "Peu de colis", title: "Moins de 20 colis : échantillon trop petit pour conclure" },
  NA: { tone: "neutral", icon: "neutral", label: "—" },
};

export function RagChip({ rag }: { rag: Rag }) {
  const d = RAG_DISPLAY[rag];
  return (
    <Chip tone={d.tone} icon={d.icon} title={d.title}>
      {d.label}
    </Chip>
  );
}

const PARCEL_TONES: Record<ParcelStatus, Tone> = {
  CREATED: "neutral",
  RECEIVED: "info",
  ASSIGNED: "info",
  OUT_FOR_DELIVERY: "info",
  FAILED_ATTEMPT: "warn",
  DELIVERED: "good",
  RETURNING: "warn",
  RETURNED: "neutral",
  CANCELLED: "neutral",
};

export function ParcelStatusChip({ status, label }: { status: ParcelStatus; label: string }) {
  const icon: IconName = status === "DELIVERED" ? "check" : status === "RETURNING" || status === "RETURNED" ? "return" : status === "FAILED_ATTEMPT" ? "alert" : "parcel";
  return <Chip tone={PARCEL_TONES[status]} icon={icon}>{label}</Chip>;
}

export function RunStatusChip({ status, label }: { status: RunStatus; label: string }) {
  const tone: Tone = status === "CLOSED" ? "good" : status === "IN_PROGRESS" ? "info" : "neutral";
  const icon: IconName = status === "CLOSED" ? "check" : status === "IN_PROGRESS" ? "truck" : "clock";
  return <Chip tone={tone} icon={icon}>{label}</Chip>;
}

export function ClaimStatusChip({ status, label, overdue }: { status: ClaimStatus; label: string; overdue: boolean }) {
  if (overdue) return <Chip tone="crit" icon="clock">En retard</Chip>;
  const tone: Tone = status === "RESOLVED" ? "good" : status === "IN_PROGRESS" ? "info" : status === "OPEN" ? "warn" : "neutral";
  return <Chip tone={tone}>{label}</Chip>;
}

export function PageHeader({ title, description, actions }: { title: string; description?: ReactNode; actions?: ReactNode }) {
  return (
    <header className="page-header">
      <div>
        <h1 id="page-title" tabIndex={-1}>{title}</h1>
        {description ? <p>{description}</p> : null}
      </div>
      {actions ? <div className="page-actions">{actions}</div> : null}
    </header>
  );
}

export function Panel({ title, description, actions, children, flush, className, id }: { title?: ReactNode; description?: ReactNode; actions?: ReactNode; children: ReactNode; flush?: boolean; className?: string; id?: string }) {
  const headingId = useId();
  return (
    <section className={cx("panel", className)} aria-labelledby={title ? headingId : undefined} id={id}>
      {title ? (
        <div className="panel-head">
          <div>
            <h2 id={headingId}>{title}</h2>
            {description ? <p>{description}</p> : null}
          </div>
          {actions ? <div className="row">{actions}</div> : null}
        </div>
      ) : null}
      <div className={cx("panel-body", flush && "flush")}>{children}</div>
    </section>
  );
}

interface FieldControlProps {
  id: string;
  "aria-describedby"?: string;
  "aria-invalid"?: boolean;
}

export function Field({ label, hint, error, className, children }: { label: string; hint?: string; error?: string; className?: string; children: (props: FieldControlProps) => ReactNode }) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const describedBy = [hint ? hintId : null, error ? errorId : null].filter(Boolean).join(" ") || undefined;
  return (
    <div className={cx("field", className)}>
      <label htmlFor={id}>{label}</label>
      {children({ id, "aria-describedby": describedBy, "aria-invalid": error ? true : undefined })}
      {hint ? <span id={hintId} className="hint">{hint}</span> : null}
      {error ? (
        <span id={errorId} className="error" role="alert">
          <Icon name="alert" size={14} />
          {error}
        </span>
      ) : null}
    </div>
  );
}

export function Callout({ tone = "neutral", icon = "info", title, children }: { tone?: Tone; icon?: IconName; title?: string; children: ReactNode }) {
  return (
    <div className={`callout tone-${tone}`} role={tone === "crit" ? "alert" : undefined}>
      <Icon name={icon} size={18} />
      <div>
        {title ? <strong>{title}</strong> : null}
        <div>{children}</div>
      </div>
    </div>
  );
}

export function EmptyState({ title, children, icon = "parcel", action }: { title: string; children?: ReactNode; icon?: IconName; action?: ReactNode }) {
  return (
    <div className="state">
      <span className="state-icon"><Icon name={icon} size={22} /></span>
      <h3>{title}</h3>
      {children ? <p className="small">{children}</p> : null}
      {action}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const message = error instanceof ApiError ? error.message : "Une erreur inattendue est survenue.";
  return (
    <div className="state" role="alert">
      <span className="state-icon"><Icon name="alert" size={22} /></span>
      <h3>Impossible de charger ces données</h3>
      <p className="small">{message}</p>
      {onRetry ? <Button icon="refresh" size="sm" onClick={onRetry}>Réessayer</Button> : null}
    </div>
  );
}

export function SkeletonLines({ lines = 4 }: { lines?: number }) {
  return (
    <div className="stack" aria-busy="true" aria-label="Chargement">
      {Array.from({ length: lines }, (_, i) => (
        <span key={i} className="skeleton" style={{ width: `${90 - (i % 3) * 15}%` }} />
      ))}
    </div>
  );
}

export function Pagination({ page, totalPages, total, onPage, label = "colis" }: { page: number; totalPages: number; total: number; onPage: (page: number) => void; label?: string }) {
  return (
    <nav className="pagination" aria-label="Pagination">
      <span>
        {fmtInt(total)} {label} · page {page} sur {totalPages}
      </span>
      <div className="row">
        <Button size="sm" icon="chevronLeft" disabled={page <= 1} onClick={() => onPage(page - 1)}>Précédente</Button>
        <Button size="sm" disabled={page >= totalPages} onClick={() => onPage(page + 1)}>Suivante</Button>
      </div>
    </nav>
  );
}

export interface TabItem<K extends string> {
  id: K;
  label: string;
}

export function Tabs<K extends string>({ tabs, value, onChange, label }: { tabs: TabItem<K>[]; value: K; onChange: (id: K) => void; label: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (event: KeyboardEvent<HTMLButtonElement>, index: number) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
    event.preventDefault();
    const next = (index + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length;
    const tab = tabs[next];
    if (tab) {
      onChange(tab.id);
      refs.current[next]?.focus();
    }
  };
  return (
    <div className="tabs" role="tablist" aria-label={label}>
      {tabs.map((tab, index) => (
        <button
          key={tab.id}
          ref={(el) => {
            refs.current[index] = el;
          }}
          type="button"
          role="tab"
          className="tab"
          id={`tab-${tab.id}`}
          aria-selected={tab.id === value}
          aria-controls={`panel-${tab.id}`}
          tabIndex={tab.id === value ? 0 : -1}
          onClick={() => onChange(tab.id)}
          onKeyDown={(event) => onKey(event, index)}
        >
          {tab.label}
        </button>
      ))}
    </div>
  );
}

export function Segmented<K extends string>({ options, value, onChange, label }: { options: { id: K; label: string }[]; value: K; onChange: (id: K) => void; label: string }) {
  return (
    <div className="segmented" role="group" aria-label={label}>
      {options.map((o) => (
        <button key={o.id} type="button" aria-pressed={o.id === value} onClick={() => onChange(o.id)}>
          {o.label}
        </button>
      ))}
    </div>
  );
}
