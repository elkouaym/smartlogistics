// Claims from sellers or recipients, with a 48-hour first-response commitment.
import { useEffect, useState, type FormEvent } from "react";

import { useFilters, useReference } from "../app/data";
import { Link, useSearchParam } from "../app/router";
import { DataTable, type Column } from "../components/DataTable";
import { Dialog } from "../components/Dialog";
import { KpiBand } from "../components/KpiBand";
import { useToast } from "../components/Toast";
import { Button, Callout, ClaimStatusChip, Field, PageHeader, Pagination, Panel } from "../components/ui";
import { api, ApiError, fieldErrors, useApi } from "../lib/api";
import { fmtDateTime, fmtInt } from "../lib/format";
import type { Claim, ClaimsPage as ClaimsResponse } from "../lib/types";

function ClaimDrawer({ claim, onClose, onChanged }: { claim: Claim | null; onClose: () => void; onChanged: (c: Claim) => void }) {
  const toast = useToast();
  const [target, setTarget] = useState("");
  const [resolution, setResolution] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    setTarget("");
    setResolution("");
    setProblem(null);
  }, [claim?.id]);

  const transition = claim?.allowed_transitions.find((t) => t.to === target);
  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!claim || !transition) return;
    if (transition.requires_resolution && resolution.trim().length < 5) {
      setProblem("Décrivez la réponse apportée (5 caractères minimum).");
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      const updated = await api<Claim>(`/claims/${claim.id}/transitions`, { method: "POST", body: { to_status: transition.to, resolution: resolution.trim() || null } });
      toast({ tone: "good", title: "Réclamation mise à jour", description: updated.status_label });
      onChanged(updated);
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "La mise à jour a échoué.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog open={claim !== null} onClose={onClose} variant="drawer" title={claim ? `Réclamation n° ${claim.id}` : "Réclamation"} description={claim?.type_label}>
      {claim ? (
        <>
          <div className="row">
            <ClaimStatusChip status={claim.status} label={claim.status_label} overdue={claim.overdue} />
          </div>
          <dl className="kv">
            <dt>Colis</dt>
            <dd><Link to={`/colis?q=${claim.parcel.tracking_code}`}>{claim.parcel.tracking_code}</Link></dd>
            <dt>Agence</dt><dd>{claim.agency.name}</dd>
            <dt>Livreur</dt><dd>{claim.courier_name ?? "—"}</dd>
            <dt>Ouverte le</dt><dd>{fmtDateTime(claim.opened_at)}</dd>
            <dt>Réponse attendue avant</dt><dd>{fmtDateTime(claim.response_due_at)}</dd>
            <dt>Première réponse</dt><dd>{fmtDateTime(claim.first_response_at)}</dd>
            <dt>Clôturée le</dt><dd>{fmtDateTime(claim.closed_at)}</dd>
            <dt>Saisie par</dt><dd>{claim.created_by_name ?? "—"}</dd>
          </dl>
          <section className="stack" style={{ gap: 6 }}>
            <h3>Description</h3>
            <p className="small">{claim.description}</p>
          </section>
          {claim.resolution ? (
            <section className="stack" style={{ gap: 6 }}>
              <h3>Réponse apportée</h3>
              <p className="small">{claim.resolution}</p>
            </section>
          ) : null}
          {claim.allowed_transitions.length ? (
            <form className="panel stack" style={{ padding: 16 }} onSubmit={submit}>
              <h3>Faire avancer la réclamation</h3>
              <Field label="Nouvelle étape">
                {(p) => (
                  <select {...p} className="select" value={target} onChange={(e) => setTarget(e.target.value)}>
                    <option value="">Choisir…</option>
                    {claim.allowed_transitions.map((t) => <option key={t.to} value={t.to}>{t.label}</option>)}
                  </select>
                )}
              </Field>
              {transition?.requires_resolution ? (
                <Field label="Réponse apportée" hint="Visible dans l'historique de la réclamation.">
                  {(p) => <textarea {...p} className="textarea" maxLength={1000} value={resolution} onChange={(e) => setResolution(e.target.value)} />}
                </Field>
              ) : null}
              {problem ? <Callout tone="crit" icon="alert">{problem}</Callout> : null}
              <div className="row">
                <Button type="submit" variant="primary" disabled={!transition} busy={busy}>Enregistrer</Button>
              </div>
            </form>
          ) : null}
        </>
      ) : null}
    </Dialog>
  );
}

function CreateClaimDialog({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (c: Claim) => void }) {
  const reference = useReference();
  const toast = useToast();
  const [form, setForm] = useState({ tracking_code: "", type: "", description: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form, value: string) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const local: Record<string, string> = {};
    if (form.tracking_code.trim().length < 6) local.tracking_code = "Saisissez le code de suivi du colis.";
    if (!form.type) local.type = "Choisissez le motif.";
    if (form.description.trim().length < 10) local.description = "Décrivez la réclamation (10 caractères minimum).";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      const claim = await api<Claim>("/claims", { method: "POST", body: { tracking_code: form.tracking_code.trim().toUpperCase(), type: form.type, description: form.description.trim() } });
      toast({ tone: "good", title: "Réclamation enregistrée", description: `Réponse attendue avant le ${fmtDateTime(claim.response_due_at)}` });
      setForm({ tracking_code: "", type: "", description: "" });
      onCreated(claim);
    } catch (err) {
      setErrors({ ...fieldErrors(err), form: err instanceof ApiError ? err.message : "L'enregistrement a échoué." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Nouvelle réclamation"
      description="Une première réponse est attendue sous 48 heures."
      footer={
        <>
          <Button onClick={onClose}>Annuler</Button>
          <Button type="submit" form="create-claim" variant="primary" busy={busy}>Enregistrer la réclamation</Button>
        </>
      }
    >
      <form id="create-claim" className="stack" onSubmit={submit} noValidate>
        <div className="form-grid">
          <Field label="Code de suivi" error={errors.tracking_code} hint="Exemple : SL2612-00042">
            {(p) => <input {...p} className="input code" autoComplete="off" value={form.tracking_code} onChange={(e) => set("tracking_code", e.target.value)} />}
          </Field>
          <Field label="Motif" error={errors.type}>
            {(p) => (
              <select {...p} className="select" value={form.type} onChange={(e) => set("type", e.target.value)}>
                <option value="">Choisir…</option>
                {reference.claim_types.map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}
              </select>
            )}
          </Field>
        </div>
        <Field label="Description" error={errors.description} hint="N'indiquez que les informations utiles au traitement.">
          {(p) => <textarea {...p} className="textarea" maxLength={1000} value={form.description} onChange={(e) => set("description", e.target.value)} />}
        </Field>
        {errors.form ? <Callout tone="crit" icon="alert">{errors.form}</Callout> : null}
      </form>
    </Dialog>
  );
}

export function ClaimsPage() {
  const reference = useReference();
  const { agencyId } = useFilters();
  const [overdueParam, setOverdueParam] = useSearchParam("overdue");
  const [status, setStatus] = useState("");
  const [type, setType] = useState("");
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<Claim | null>(null);
  const [creating, setCreating] = useState(false);
  const overdue = overdueParam === "true";
  const { data, error, loading, reload } = useApi<ClaimsResponse>("/claims", { agency_id: agencyId, status, type, overdue: overdue ? true : null, page, page_size: 20 });
  useEffect(() => setPage(1), [agencyId, status, type, overdue]);

  const columns: Column<Claim>[] = [
    { key: "id", header: "N°", render: (c) => <span className="code">{c.id}</span> },
    { key: "parcel", header: "Colis", render: (c) => <><div className="cell-title code">{c.parcel.tracking_code}</div><div className="cell-sub">{c.agency.name}</div></> },
    { key: "type", header: "Motif", render: (c) => c.type_label },
    { key: "status", header: "Statut", render: (c) => <ClaimStatusChip status={c.status} label={c.status_label} overdue={c.overdue} /> },
    { key: "courier", header: "Livreur", render: (c) => c.courier_name ?? <span className="muted">—</span> },
    { key: "opened", header: "Ouverte le", numeric: true, render: (c) => fmtDateTime(c.opened_at) },
    { key: "due", header: "Réponse avant", numeric: true, render: (c) => (c.first_response_at ? <span className="muted">répondu</span> : fmtDateTime(c.response_due_at)) },
  ];

  return (
    <>
      <PageHeader
        title="Réclamations"
        description="Suivi des réclamations des vendeurs et des destinataires. Engagement : première réponse sous 48 heures."
        actions={<Button variant="primary" icon="plus" onClick={() => setCreating(true)}>Nouvelle réclamation</Button>}
      />
      {data ? (
        <KpiBand
          label="État des réclamations"
          items={[
            { label: "Ouvertes", value: fmtInt(data.summary.open) },
            { label: "En cours de traitement", value: fmtInt(data.summary.in_progress) },
            { label: "Sans réponse après 48 h", value: fmtInt(data.summary.overdue), note: data.summary.overdue ? "à traiter en priorité" : undefined },
          ]}
        />
      ) : null}
      <Panel flush>
        <div className="filters">
          <Field label="Statut">
            {(p) => (
              <select {...p} className="select select-compact" value={status} onChange={(e) => setStatus(e.target.value)}>
                <option value="">Tous</option>
                {reference.claim_statuses.map((s) => <option key={s.code} value={s.code}>{s.label}</option>)}
              </select>
            )}
          </Field>
          <Field label="Motif">
            {(p) => (
              <select {...p} className="select select-compact" value={type} onChange={(e) => setType(e.target.value)}>
                <option value="">Tous</option>
                {reference.claim_types.map((t) => <option key={t.code} value={t.code}>{t.label}</option>)}
              </select>
            )}
          </Field>
          <label className="row small check-inline">
            <input type="checkbox" checked={overdue} onChange={(e) => setOverdueParam(e.target.checked ? "true" : null)} />
            Sans réponse après 48 h
          </label>
        </div>
        <DataTable
          caption="Liste des réclamations"
          columns={columns}
          rows={data?.items}
          rowKey={(c) => c.id}
          loading={loading}
          error={error}
          onRetry={reload}
          onRowClick={setSelected}
          rowLabel={(c) => `Ouvrir la réclamation ${c.id}`}
        />
        {data && data.total > 0 ? <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onPage={setPage} label="réclamations" /> : null}
      </Panel>
      <ClaimDrawer
        claim={selected}
        onClose={() => setSelected(null)}
        onChanged={(c) => {
          setSelected(c);
          reload();
        }}
      />
      <CreateClaimDialog
        open={creating}
        onClose={() => setCreating(false)}
        onCreated={(c) => {
          setCreating(false);
          reload();
          setSelected(c);
        }}
      />
    </>
  );
}
