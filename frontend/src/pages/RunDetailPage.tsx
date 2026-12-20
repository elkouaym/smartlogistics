// One run: start it on the day, check every parcel at the end of the day and reconcile the cash.
import { useEffect, useMemo, useState, type FormEvent } from "react";

import { useReference } from "../app/data";
import { Link } from "../app/router";
import { ConfirmDialog } from "../components/Dialog";
import { KpiBand } from "../components/KpiBand";
import { useToast } from "../components/Toast";
import { Button, Callout, Chip, ErrorState, Field, PageHeader, Panel, ParcelStatusChip, RunStatusChip, SkeletonLines } from "../components/ui";
import { api, ApiError, useApi } from "../lib/api";
import { fmtDateTime, fmtDayLong, fmtInt, fmtMad } from "../lib/format";
import type { RunDetail, RunStop, StopOutcome } from "../lib/types";

interface Draft {
  outcome: StopOutcome | "";
  reason: string;
}

const OUTCOMES: { id: StopOutcome; label: string }[] = [
  { id: "DELIVERED", label: "Livré" },
  { id: "FAILED", label: "Échec" },
  { id: "REFUSED", label: "Refusé" },
];

function parseMad(text: string): number | null {
  const clean = text.replace(/\s/g, "").replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(clean)) return null;
  return Math.round(Number(clean) * 100);
}

function CashSummary({ expected, declared, gap }: { expected: number | null; declared: number | null; gap: number | null }) {
  return (
    <div className="cash-summary" role="group" aria-label="Rapprochement de caisse">
      <div>
        <div className="tiny">Attendu</div>
        <div className="code" style={{ fontSize: 20 }}>{fmtMad(expected)}</div>
      </div>
      <div>
        <div className="tiny">Déclaré par le livreur</div>
        <div className="code" style={{ fontSize: 20 }}>{fmtMad(declared)}</div>
      </div>
      <div>
        <div className="tiny">Écart</div>
        <div className="row">
          <span className="code" style={{ fontSize: 20 }}>{fmtMad(gap)}</span>
          {gap === null ? null : gap === 0 ? (
            <Chip tone="good" icon="good">Caisse juste</Chip>
          ) : (
            <Chip tone={gap < 0 ? "crit" : "warn"} icon="alert">{gap < 0 ? "Manquant" : "Excédent"}</Chip>
          )}
        </div>
      </div>
    </div>
  );
}

function StopsTable({ stops, onRemove }: { stops: RunStop[]; onRemove?: (stop: RunStop) => void }) {
  return (
    <div className="table-wrap">
      <table className="table">
        <caption className="sr-only">Colis de la tournée</caption>
        <thead>
          <tr>
            <th scope="col">Colis</th>
            <th scope="col">Secteur</th>
            <th scope="col">Statut</th>
            <th scope="col">Résultat</th>
            <th scope="col" className="num">À encaisser</th>
            {onRemove ? <th scope="col"><span className="sr-only">Action</span></th> : null}
          </tr>
        </thead>
        <tbody>
          {stops.map((s) => (
            <tr key={s.parcel_id}>
              <td>
                <div className="cell-title code">{s.tracking_code}</div>
                <div className="cell-sub">{`${s.recipient_name} · ${s.seller_name}`}</div>
              </td>
              <td>{s.sector_name}</td>
              <td><ParcelStatusChip status={s.status} label={s.status_label} /></td>
              <td>{s.outcome_label ? `${s.outcome_label}${s.failure_reason_label ? ` — ${s.failure_reason_label}` : ""}` : <span className="muted">—</span>}</td>
              <td className="num">{fmtMad(s.cod_amount_cents)}</td>
              {onRemove ? (
                <td className="num">
                  <Button size="sm" variant="ghost" icon="trash" onClick={() => onRemove(s)}>Retirer</Button>
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function CloseForm({ detail, onClosed }: { detail: RunDetail; onClosed: (result: RunDetail) => void }) {
  const reference = useReference();
  const [drafts, setDrafts] = useState<Record<number, Draft>>({});
  const [cash, setCash] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState<{ stops?: string; cash?: string; form?: string }>({});

  useEffect(() => {
    const initial: Record<number, Draft> = {};
    detail.stops.forEach((s) => (initial[s.parcel_id] = { outcome: "", reason: "" }));
    setDrafts(initial);
  }, [detail]);

  const set = (id: number, patch: Partial<Draft>) =>
    setDrafts((current) => ({ ...current, [id]: { ...(current[id] ?? { outcome: "", reason: "" }), ...patch } }));

  const expected = useMemo(
    () => detail.stops.reduce((sum, s) => (drafts[s.parcel_id]?.outcome === "DELIVERED" ? sum + s.cod_amount_cents : sum), 0),
    [detail, drafts],
  );
  const declared = parseMad(cash);
  const pending = detail.stops.filter((s) => !drafts[s.parcel_id]?.outcome).length;
  const missingReason = detail.stops.filter((s) => drafts[s.parcel_id]?.outcome === "FAILED" && !drafts[s.parcel_id]?.reason).length;

  const markAllDelivered = () =>
    setDrafts((current) => {
      const next = { ...current };
      detail.stops.forEach((s) => {
        if (!next[s.parcel_id]?.outcome) next[s.parcel_id] = { outcome: "DELIVERED", reason: "" };
      });
      return next;
    });

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const local: typeof errors = {};
    if (pending > 0) local.stops = `${pending} colis sans résultat : chaque colis doit être pointé.`;
    else if (missingReason > 0) local.stops = `${missingReason} échec(s) sans motif.`;
    if (declared === null) local.cash = "Saisissez le montant remis par le livreur (0 s'il n'a rien encaissé).";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      const result = await api<RunDetail>(`/runs/${detail.run.id}/close`, {
        method: "POST",
        body: {
          declared_cash_cents: declared,
          stops: detail.stops.map((s) => {
            const d = drafts[s.parcel_id];
            return { parcel_id: s.parcel_id, outcome: d?.outcome, failure_reason: d?.outcome === "FAILED" ? d.reason : null };
          }),
        },
      });
      onClosed(result);
    } catch (err) {
      setErrors({ form: err instanceof ApiError ? err.message : "La clôture a échoué." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} noValidate className="stack">
      <Panel
        title="Pointage de fin de journée"
        description="Indiquez le résultat de chaque colis. Au troisième échec, le colis part automatiquement en retour vers le vendeur."
        actions={<Button size="sm" icon="check" onClick={markAllDelivered} disabled={pending === 0}>Marquer les autres comme livrés</Button>}
        flush
      >
        {detail.stops.map((s) => {
          const d = drafts[s.parcel_id] ?? { outcome: "", reason: "" };
          const name = `outcome-${s.parcel_id}`;
          return (
            <div key={s.parcel_id} className="pointage-row">
              <div>
                <div className="code">{s.tracking_code}</div>
                <div className="tiny">{`${s.recipient_name} — ${s.recipient_address}`}</div>
                <div className="tiny">{`${s.sector_name} · ${fmtMad(s.cod_amount_cents)} · tentative ${s.attempt_no} sur 3`}</div>
              </div>
              <div className="row">
                <div className="choice-group" role="radiogroup" aria-label={`Résultat pour ${s.tracking_code}`}>
                  {OUTCOMES.map((o) => (
                    <label key={o.id}>
                      <input
                        type="radio"
                        name={name}
                        value={o.id}
                        checked={d.outcome === o.id}
                        onChange={() => set(s.parcel_id, { outcome: o.id, reason: o.id === "FAILED" ? d.reason : "" })}
                      />
                      {o.label}
                    </label>
                  ))}
                </div>
                {d.outcome === "FAILED" ? (
                  <>
                    <label className="sr-only" htmlFor={`reason-${s.parcel_id}`}>{`Motif d'échec pour ${s.tracking_code}`}</label>
                    <select
                      id={`reason-${s.parcel_id}`}
                      className="select select-compact"
                      style={{ width: "auto", minWidth: 200 }}
                      value={d.reason}
                      aria-invalid={errors.stops && !d.reason ? true : undefined}
                      onChange={(e) => set(s.parcel_id, { reason: e.target.value })}
                    >
                      <option value="">Motif de l'échec…</option>
                      {reference.failure_reasons.map((r) => <option key={r.code} value={r.code}>{r.label}</option>)}
                    </select>
                  </>
                ) : null}
              </div>
            </div>
          );
        })}
        {errors.stops ? <div style={{ padding: 16 }}><Callout tone="crit" icon="alert">{errors.stops}</Callout></div> : null}
      </Panel>

      <Panel title="Caisse" description="Montant attendu = somme des montants à encaisser des colis livrés.">
        <div className="stack">
          <div className="form-grid">
            <Field label="Montant remis par le livreur (DH)" error={errors.cash}>
              {(p) => <input {...p} className="input" inputMode="decimal" autoComplete="off" value={cash} onChange={(e) => setCash(e.target.value)} />}
            </Field>
          </div>
          <CashSummary expected={expected} declared={declared} gap={declared === null ? null : declared - expected} />
          {errors.form ? <Callout tone="crit" icon="alert">{errors.form}</Callout> : null}
          <div className="row">
            <Button type="submit" variant="primary" icon="check" busy={busy}>Clôturer la tournée</Button>
            <span className="tiny">{pending ? `${pending} colis restent à pointer.` : "Tous les colis sont pointés."}</span>
          </div>
        </div>
      </Panel>
    </form>
  );
}

export function RunDetailPage({ id }: { id: number }) {
  const reference = useReference();
  const toast = useToast();
  const { data, error, reload } = useApi<RunDetail>(`/runs/${id}`);
  const [detail, setDetail] = useState<RunDetail | undefined>(undefined);
  const [confirmStart, setConfirmStart] = useState(false);
  const [removing, setRemoving] = useState<RunStop | null>(null);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  useEffect(() => setDetail(data), [data]);

  if (error) {
    return (
      <>
        <PageHeader title="Tournée" />
        <ErrorState error={error} onRetry={reload} />
        <Link to="/tournees">Retour aux tournées</Link>
      </>
    );
  }
  if (!detail) {
    return (
      <>
        <PageHeader title="Tournée" />
        <Panel><SkeletonLines lines={8} /></Panel>
      </>
    );
  }

  const run = detail.run;
  const isToday = run.run_date === reference.today;

  const start = async () => {
    setBusy(true);
    setActionError(null);
    try {
      const result = await api<RunDetail>(`/runs/${run.id}/start`, { method: "POST" });
      setDetail(result);
      toast({ tone: "good", title: "Tournée démarrée", description: `${result.run.parcel_count} colis en livraison` });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Le démarrage a échoué.");
    } finally {
      setBusy(false);
      setConfirmStart(false);
    }
  };

  const remove = async () => {
    if (!removing) return;
    setBusy(true);
    setActionError(null);
    try {
      const result = await api<RunDetail>(`/runs/${run.id}/parcels/${removing.parcel_id}`, { method: "DELETE" });
      setDetail(result);
      toast({ tone: "good", title: "Colis retiré", description: `${removing.tracking_code} revient dans les colis à planifier` });
    } catch (err) {
      setActionError(err instanceof ApiError ? err.message : "Le retrait a échoué.");
    } finally {
      setBusy(false);
      setRemoving(null);
    }
  };

  return (
    <>
      <PageHeader
        title={`Tournée de ${run.courier.name}`}
        description={
          <span className="row" style={{ gap: 8 }}>
            <RunStatusChip status={run.status} label={run.status_label} />
            <span>{`${fmtDayLong(run.run_date)} · ${run.agency.name} · ${run.courier.vehicle_label}`}</span>
          </span>
        }
        actions={
          <>
            <Link to={`/tournees?date=${run.run_date}`} className="btn btn-ghost">Toutes les tournées du jour</Link>
            {run.status === "PLANNED" ? (
              <Button variant="primary" icon="play" disabled={!isToday || run.parcel_count === 0} onClick={() => setConfirmStart(true)}>
                Démarrer la tournée
              </Button>
            ) : null}
          </>
        }
      />
      {run.status === "PLANNED" && !isToday ? <Callout icon="clock">Une tournée ne peut démarrer que le jour prévu.</Callout> : null}
      {actionError ? <Callout tone="crit" icon="alert">{actionError}</Callout> : null}
      {detail.summary ? (
        <Callout tone={detail.summary.cash_gap_cents === 0 ? "good" : "warn"} icon={detail.summary.cash_gap_cents === 0 ? "good" : "alert"} title="Tournée clôturée">
          {detail.summary.message}
        </Callout>
      ) : null}

      <KpiBand
        label="Résumé de la tournée"
        items={[
          { label: "Colis", value: fmtInt(run.parcel_count), note: `capacité ${run.courier.capacity}` },
          { label: "Livrés", value: fmtInt(run.delivered) },
          { label: "Échecs", value: fmtInt(run.failed) },
          { label: "Refus", value: fmtInt(run.refused) },
          { label: "À encaisser (si tout est livré)", value: fmtMad(run.cod_total_cents) },
        ]}
      />

      {run.status === "IN_PROGRESS" ? (
        <CloseForm
          detail={detail}
          onClosed={(result) => {
            setDetail(result);
            toast({ tone: "good", title: "Tournée clôturée", description: result.summary?.message });
            window.scrollTo(0, 0);
          }}
        />
      ) : (
        <>
          {run.status === "CLOSED" ? (
            <Panel title="Caisse" description={`Clôturée le ${fmtDateTime(run.closed_at)}`}>
              <CashSummary expected={run.expected_cash_cents} declared={run.declared_cash_cents} gap={run.cash_gap_cents} />
            </Panel>
          ) : null}
          <Panel title="Colis de la tournée" description={run.status === "PLANNED" ? "Vous pouvez retirer un colis tant que la tournée n'a pas démarré." : undefined} flush>
            <StopsTable stops={detail.stops} onRemove={run.status === "PLANNED" ? setRemoving : undefined} />
          </Panel>
        </>
      )}

      <ConfirmDialog
        open={confirmStart}
        title="Démarrer la tournée ?"
        confirmLabel="Démarrer"
        busy={busy}
        onConfirm={() => void start()}
        onClose={() => setConfirmStart(false)}
      >
        <p>{`Les ${run.parcel_count} colis passent « en livraison » et une tentative est comptée pour chacun. Cette action ne peut pas être annulée.`}</p>
      </ConfirmDialog>
      <ConfirmDialog
        open={removing !== null}
        title="Retirer ce colis ?"
        confirmLabel="Retirer"
        busy={busy}
        onConfirm={() => void remove()}
        onClose={() => setRemoving(null)}
      >
        <p>{removing ? `${removing.tracking_code} sera retiré de la tournée et reviendra dans les colis à planifier.` : ""}</p>
      </ConfirmDialog>
    </>
  );
}
