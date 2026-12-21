import { useEffect, useMemo, useState, type FormEvent } from "react";

import { useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { useRouter, useSearchParam } from "../app/router";
import { DataTable, type Column, type SortState } from "../components/DataTable";
import { Dialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { Button, Callout, Chip, ErrorState, Field, LinkButton, PageHeader, Pagination, Panel, ParcelStatusChip, SkeletonLines } from "../components/ui";
import { api, ApiError, downloadHref, fieldErrors, useApi } from "../lib/api";
import { fmtDate, fmtDateTime, fmtInt, fmtMad } from "../lib/format";
import type { Page, ParcelDetailResponse, ParcelStatus, ParcelSummary } from "../lib/types";

const PAGE_SIZE = 25;

function ParcelDrawer({ parcelId, onClose, onChanged }: { parcelId: number | null; onClose: () => void; onChanged: () => void }) {
  const reference = useReference();
  const toast = useToast();
  const { data, error, reload } = useApi<ParcelDetailResponse>(parcelId ? `/parcels/${parcelId}` : null);
  const [target, setTarget] = useState<ParcelStatus | "">("");
  const [reason, setReason] = useState("");
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    setTarget("");
    setReason("");
    setNote("");
    setProblem(null);
  }, [parcelId]);

  const transition = data?.allowed_transitions.find((t) => t.to === target);
  const allowedReasons = reference.return_reasons.filter(
    (r) => (data?.parcel.attempts ?? 0) > 0 || (r.code !== "REFUSED" && r.code !== "UNREACHABLE"),
  );

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!parcelId || !target) return;
    if (transition?.requires_reason && !reason) {
      setProblem("Choisissez un motif de retour.");
      return;
    }
    setBusy(true);
    setProblem(null);
    try {
      await api(`/parcels/${parcelId}/transitions`, {
        method: "POST",
        body: { to_status: target, return_reason: reason || null, note: note.trim() || null },
      });
      toast({ tone: "good", title: "Statut mis à jour", description: transition?.label });
      setTarget("");
      reload();
      onChanged();
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "Échec de la mise à jour.");
    } finally {
      setBusy(false);
    }
  };

  const p = data?.parcel;
  return (
    <Dialog open={parcelId !== null} onClose={onClose} variant="drawer" title={p ? `Colis ${p.tracking_code}` : "Colis"} description={p ? `${p.seller.name} → ${p.sector.name}` : undefined}>
      {error ? <ErrorState error={error} onRetry={reload} /> : null}
      {!data && !error ? <SkeletonLines lines={8} /> : null}
      {p && data ? (
        <>
          <div className="row">
            <ParcelStatusChip status={p.status} label={p.status_label} />
            {p.return_reason_label ? <Chip tone="neutral" icon="return">{p.return_reason_label}</Chip> : null}
            <Chip tone="neutral">{`${p.attempts} tentative${p.attempts > 1 ? "s" : ""} sur 3`}</Chip>
          </div>
          {p.anonymized_at ? <Callout icon="shield">Les données du destinataire ont été anonymisées le {fmtDate(p.anonymized_at)}.</Callout> : null}
          <dl className="kv">
            <dt>Destinataire</dt><dd>{p.recipient_name}</dd>
            <dt>Téléphone</dt><dd>{p.recipient_phone}</dd>
            <dt>Adresse</dt><dd>{p.recipient_address}</dd>
            <dt>Agence</dt><dd>{p.agency.name}</dd>
            <dt>Livreur</dt><dd>{p.courier?.name ?? "Non affecté"}</dd>
            <dt>Catégorie</dt><dd>{p.category.label}</dd>
            <dt>À encaisser</dt><dd className="code">{fmtMad(p.cod_amount_cents)}</dd>
            <dt>Frais vendeur</dt><dd>{fmtMad(p.delivery_fee_cents)} livraison · {fmtMad(p.return_fee_cents)} retour</dd>
          </dl>

          {data.allowed_transitions.length > 0 ? (
            <form className="panel" onSubmit={submit} style={{ padding: 16 }}>
              <div className="stack" style={{ gap: 12 }}>
                <h3>Changer le statut</h3>
                <Field label="Nouveau statut">
                  {(fp) => (
                    <select {...fp} className="select" value={target} onChange={(e) => setTarget(e.target.value as ParcelStatus | "")}>
                      <option value="">Choisir…</option>
                      {data.allowed_transitions.map((t) => (
                        <option key={t.to} value={t.to}>{t.label}</option>
                      ))}
                    </select>
                  )}
                </Field>
                {transition?.requires_reason ? (
                  <Field label="Motif du retour">
                    {(fp) => (
                      <select {...fp} className="select" value={reason} onChange={(e) => setReason(e.target.value)}>
                        <option value="">Choisir…</option>
                        {allowedReasons.map((r) => (
                          <option key={r.code} value={r.code}>{r.label}</option>
                        ))}
                      </select>
                    )}
                  </Field>
                ) : null}
                {target ? (
                  <Field label="Note (facultative)">{(fp) => <input {...fp} className="input" value={note} maxLength={300} onChange={(e) => setNote(e.target.value)} />}</Field>
                ) : null}
                {problem ? <Callout tone="crit" icon="alert">{problem}</Callout> : null}
                <div className="row">
                  <Button type="submit" variant="primary" disabled={!target} busy={busy}>Enregistrer</Button>
                </div>
              </div>
            </form>
          ) : (
            <p className="tiny">L'affectation, le départ et les résultats de livraison se gèrent depuis les tournées.</p>
          )}

          <section className="stack" style={{ gap: 8 }}>
            <h3>Historique</h3>
            <ol className="timeline">
              {data.history.map((h, i) => (
                <li key={h.id} className={i === data.history.length - 1 ? "current" : undefined}>
                  <strong>{h.to_label}</strong>
                  {h.note ? <span className="muted"> — {h.note}</span> : null}
                  <div className="when">{fmtDateTime(h.changed_at)}{h.changed_by_name ? ` · ${h.changed_by_name}` : ""}</div>
                </li>
              ))}
            </ol>
          </section>

          {data.stops.length > 0 ? (
            <section className="stack" style={{ gap: 8 }}>
              <h3>Tentatives de livraison</h3>
              <table className="table">
                <thead>
                  <tr><th>#</th><th>Tournée</th><th>Livreur</th><th>Résultat</th></tr>
                </thead>
                <tbody>
                  {data.stops.map((s) => (
                    <tr key={s.run_id}>
                      <td>{s.attempt_no}</td>
                      <td>{fmtDate(s.run_date)}</td>
                      <td>{s.courier_name}</td>
                      <td>{s.outcome ? (s.outcome === "FAILED" ? `Échec — ${s.failure_reason_label ?? ""}` : s.outcome === "DELIVERED" ? "Livré" : "Refusé") : "En cours"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          ) : null}
        </>
      ) : null}
    </Dialog>
  );
}

function CreateParcelDialog({ open, onClose, onCreated }: { open: boolean; onClose: () => void; onCreated: (id: number) => void }) {
  const reference = useReference();
  const user = useUser();
  const toast = useToast();
  const sectors = reference.sectors.filter((s) => user.role === "ADMIN" || s.agency_id === user.agency_id);
  const [form, setForm] = useState({ seller_id: "", sector_id: "", category_code: "", recipient_name: "", recipient_phone: "", recipient_address: "", cod: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form, value: string) => setForm((f) => ({ ...f, [key]: value }));

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const local: Record<string, string> = {};
    if (!form.seller_id) local.seller_id = "Choisissez un vendeur.";
    if (!form.sector_id) local.sector_id = "Choisissez un secteur.";
    if (!form.category_code) local.category_code = "Choisissez une catégorie.";
    if (form.recipient_name.trim().length < 2) local.recipient_name = "Indiquez le nom du destinataire.";
    if (!/^\+?[0-9][0-9 .-]{7,19}$/.test(form.recipient_phone.trim())) local.recipient_phone = "Numéro invalide (exemple : +212 6 12 34 56 78).";
    if (form.recipient_address.trim().length < 5) local.recipient_address = "Adresse trop courte.";
    const amount = Number(form.cod.replace(",", "."));
    if (form.cod.trim() === "" || Number.isNaN(amount) || amount < 0) local.cod_amount_cents = "Montant invalide.";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      const result = await api<ParcelDetailResponse>("/parcels", {
        method: "POST",
        body: {
          seller_id: Number(form.seller_id),
          sector_id: Number(form.sector_id),
          category_code: form.category_code,
          recipient_name: form.recipient_name.trim(),
          recipient_phone: form.recipient_phone.trim(),
          recipient_address: form.recipient_address.trim(),
          cod_amount_cents: Math.round(amount * 100),
        },
      });
      toast({ tone: "good", title: "Colis enregistré", description: result.parcel.tracking_code });
      setForm({ seller_id: "", sector_id: "", category_code: "", recipient_name: "", recipient_phone: "", recipient_address: "", cod: "" });
      onCreated(result.parcel.id);
    } catch (err) {
      setErrors({ ...fieldErrors(err), form: err instanceof ApiError ? err.message : "Échec de l'enregistrement." });
    } finally {
      setBusy(false);
    }
  };

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Nouveau colis"
      description="Les frais de livraison et de retour sont repris du tarif du vendeur."
      footer={
        <>
          <Button onClick={onClose}>Annuler</Button>
          <Button type="submit" variant="primary" form="create-parcel" busy={busy}>Enregistrer le colis</Button>
        </>
      }
    >
      <form id="create-parcel" className="form-grid" onSubmit={submit} noValidate>
        <Field label="Vendeur" error={errors.seller_id}>
          {(p) => (
            <select {...p} className="select" value={form.seller_id} onChange={(e) => set("seller_id", e.target.value)}>
              <option value="">Choisir…</option>
              {reference.sellers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          )}
        </Field>
        <Field label="Secteur de livraison" error={errors.sector_id}>
          {(p) => (
            <select {...p} className="select" value={form.sector_id} onChange={(e) => set("sector_id", e.target.value)}>
              <option value="">Choisir…</option>
              {reference.agencies.map((a) => {
                const items = sectors.filter((s) => s.agency_id === a.id);
                return items.length ? (
                  <optgroup key={a.id} label={a.name}>
                    {items.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
                  </optgroup>
                ) : null;
              })}
            </select>
          )}
        </Field>
        <Field label="Catégorie" error={errors.category_code}>
          {(p) => (
            <select {...p} className="select" value={form.category_code} onChange={(e) => set("category_code", e.target.value)}>
              <option value="">Choisir…</option>
              {reference.categories.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
            </select>
          )}
        </Field>
        <Field label="Montant à encaisser (DH)" error={errors.cod_amount_cents} hint="0 si le colis est déjà payé.">
          {(p) => <input {...p} className="input" inputMode="decimal" value={form.cod} onChange={(e) => set("cod", e.target.value)} />}
        </Field>
        <Field label="Nom du destinataire" error={errors.recipient_name}>
          {(p) => <input {...p} className="input" autoComplete="off" value={form.recipient_name} onChange={(e) => set("recipient_name", e.target.value)} />}
        </Field>
        <Field label="Téléphone du destinataire" error={errors.recipient_phone}>
          {(p) => <input {...p} className="input" type="tel" autoComplete="off" value={form.recipient_phone} onChange={(e) => set("recipient_phone", e.target.value)} />}
        </Field>
        <Field label="Adresse de livraison" error={errors.recipient_address} className="span-2" hint="Seules les informations utiles à la livraison sont conservées.">
          {(p) => <input {...p} className="input" autoComplete="off" value={form.recipient_address} onChange={(e) => set("recipient_address", e.target.value)} />}
        </Field>
        {errors.form ? <div className="span-2"><Callout tone="crit" icon="alert">{errors.form}</Callout></div> : null}
      </form>
    </Dialog>
  );
}

function ReceiveDialog({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<{ received: string[]; errors: { tracking_code: string; message: string }[] } | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const codes = text.split(/[\s,;]+/).map((c) => c.trim()).filter(Boolean);
  const submit = async () => {
    setBusy(true);
    setProblem(null);
    try {
      const data = await api<{ received: string[]; errors: { tracking_code: string; message: string }[] }>("/parcels/receive", { method: "POST", body: { tracking_codes: codes } });
      setResult(data);
      if (data.received.length) onDone();
    } catch (err) {
      setProblem(err instanceof ApiError ? err.message : "Échec du pointage.");
    } finally {
      setBusy(false);
    }
  };
  const close = () => {
    setText("");
    setResult(null);
    onClose();
  };
  return (
    <Dialog
      open={open}
      onClose={close}
      title="Pointer des arrivées"
      description="Scannez ou collez les codes de suivi des colis reçus en agence, un par ligne."
      footer={
        <>
          <Button onClick={close}>Fermer</Button>
          <Button variant="primary" icon="scan" disabled={codes.length === 0} busy={busy} onClick={() => void submit()}>
            {`Pointer ${codes.length} colis`}
          </Button>
        </>
      }
    >
      <Field label="Codes de suivi" hint="Exemple : SL2612-00042">
        {(p) => <textarea {...p} className="textarea code" rows={6} value={text} onChange={(e) => setText(e.target.value)} />}
      </Field>
      {problem ? <Callout tone="crit" icon="alert">{problem}</Callout> : null}
      {result ? (
        <div className="stack" style={{ gap: 8 }}>
          <Callout tone={result.received.length ? "good" : "neutral"} icon="good">{`${result.received.length} colis reçu(s) en agence.`}</Callout>
          {result.errors.length ? (
            <ul className="contributors">
              {result.errors.map((e) => (
                <li key={e.tracking_code}><span className="code">{e.tracking_code}</span><span className="muted">{e.message}</span></li>
              ))}
            </ul>
          ) : null}
        </div>
      ) : null}
    </Dialog>
  );
}

function ImportDialog({ open, onClose, onDone }: { open: boolean; onClose: () => void; onDone: () => void }) {
  const [file, setFile] = useState<File | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [created, setCreated] = useState<number | null>(null);
  const submit = async () => {
    if (!file) return;
    setBusy(true);
    setError(null);
    const form = new FormData();
    form.append("file", file);
    try {
      const data = await api<{ created: number }>("/parcels/import", { method: "POST", form });
      setCreated(data.created);
      onDone();
    } catch (err) {
      setError(err instanceof ApiError ? err : new ApiError(0, "UNKNOWN", "Échec de l'import."));
    } finally {
      setBusy(false);
    }
  };
  const details = Array.isArray(error?.details) ? (error?.details as { line?: number; field?: string; message?: string }[]) : [];
  const close = () => {
    setFile(null);
    setError(null);
    setCreated(null);
    onClose();
  };
  return (
    <Dialog
      open={open}
      onClose={close}
      variant="wide"
      title="Importer des colis"
      description="Le fichier est vérifié en entier : si une ligne est invalide, aucun colis n'est créé."
      footer={
        <>
          <LinkButton href={downloadHref("/parcels/import/template")} icon="download" download>Modèle CSV</LinkButton>
          <Button onClick={close}>Fermer</Button>
          <Button variant="primary" icon="upload" disabled={!file} busy={busy} onClick={() => void submit()}>Importer</Button>
        </>
      }
    >
      <Field label="Fichier CSV (UTF-8, séparateur ; ou ,)" hint="Colonnes : seller_name, agency_code, sector_name, category_code, recipient_name, recipient_phone, recipient_address, cod_amount_mad">
        {(p) => <input {...p} className="input" type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />}
      </Field>
      {created !== null ? <Callout tone="good" icon="good">{`${created} colis créés.`}</Callout> : null}
      {error ? (
        <div className="stack" style={{ gap: 8 }}>
          <Callout tone="crit" icon="alert">{error.message}</Callout>
          {details.length ? (
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Ligne</th><th>Colonne</th><th>Problème</th></tr></thead>
                <tbody>
                  {details.slice(0, 50).map((d, i) => (
                    <tr key={i}><td>{d.line ?? "—"}</td><td className="code">{d.field}</td><td>{d.message}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
        </div>
      ) : null}
    </Dialog>
  );
}

export function ParcelsPage() {
  const reference = useReference();
  const user = useUser();
  const { query } = useFilters();
  const { location } = useRouter();
  const [statusParam, setStatusParam] = useSearchParam("status");
  const [selected, setSelected] = useState<number | null>(null);
  const [dialog, setDialog] = useState<"create" | "receive" | "import" | null>(null);
  const initialQ = location.search.get("q") ?? "";
  const [allDates, setAllDates] = useState(location.search.has("status") || initialQ !== "");
  const [search, setSearch] = useState(initialQ);
  const [moreFilters, setMoreFilters] = useState(false);
  const [q, setQ] = useState(initialQ);
  const [filters, setFilters] = useState({ sector_id: "", seller_id: "", courier_id: "", category: "" });
  const [page, setPage] = useState(1);
  const [sort, setSort] = useState<SortState>({ key: location.search.get("sort") ?? "received_at", order: location.search.get("order") === "asc" ? "asc" : "desc" });

  const params = useMemo(
    () => ({
      ...(allDates ? { agency_id: query.agency_id } : query),
      status: statusParam,
      q,
      ...filters,
      sort: sort.key,
      order: sort.order,
      page,
      page_size: PAGE_SIZE,
    }),
    [allDates, query, statusParam, q, filters, sort, page],
  );
  const { data, error, loading, reload } = useApi<Page<ParcelSummary>>("/parcels", params);
  useEffect(() => setPage(1), [allDates, query, statusParam, q, filters, sort]);

  const sectors = reference.sectors.filter((s) => user.role === "ADMIN" || s.agency_id === user.agency_id);
  const couriers = reference.couriers;
  const setFilter = (key: keyof typeof filters, value: string) => setFilters((f) => ({ ...f, [key]: value }));

  const columns: Column<ParcelSummary>[] = [
    { key: "tracking_code", header: "Suivi", sortKey: "tracking_code", render: (p) => <><div className="cell-title code">{p.tracking_code}</div><div className="cell-sub">{p.recipient_name}</div></> },
    { key: "status", header: "Statut", sortKey: "status", render: (p) => <ParcelStatusChip status={p.status} label={p.status_label} /> },
    { key: "seller", header: "Vendeur", render: (p) => p.seller.name },
    { key: "sector", header: "Secteur", render: (p) => <><div>{p.sector.name}</div>{user.role === "ADMIN" ? <div className="cell-sub">{p.agency.name}</div> : null}</> },
    { key: "courier", header: "Livreur", render: (p) => p.courier?.name ?? <span className="muted">—</span> },
    { key: "attempts", header: "Tentatives", sortKey: "attempts", numeric: true, render: (p) => p.attempts },
    { key: "cod", header: "À encaisser", sortKey: "cod_amount", numeric: true, render: (p) => fmtMad(p.cod_amount_cents) },
    { key: "received_at", header: "Prise en charge", sortKey: "received_at", numeric: true, render: (p) => fmtDate(p.received_at ?? p.created_at) },
  ];

  return (
    <>
      <PageHeader
        title="Colis"
        description="Recherche, détail et suivi de chaque colis, de l'enregistrement au retour éventuel."
        actions={
          <>
            <Button icon="scan" onClick={() => setDialog("receive")}>Pointer des arrivées</Button>
            <Button icon="upload" onClick={() => setDialog("import")}>Importer un fichier</Button>
            <Button icon="plus" variant="primary" onClick={() => setDialog("create")}>Nouveau colis</Button>
          </>
        }
      />
      <Panel flush>
        <form
          className={moreFilters ? "filters" : "filters filters-folded"}
          role="search"
          onSubmit={(event) => {
            event.preventDefault();
            setQ(search.trim());
          }}
        >
          <Field label="Rechercher" className="wide" hint="Code de suivi, destinataire ou vendeur">
            {(p) => <input {...p} className="input input-compact" type="search" value={search} onChange={(e) => setSearch(e.target.value)} onBlur={() => setQ(search.trim())} />}
          </Field>
          <button type="button" className="filters-toggle" aria-expanded={moreFilters} onClick={() => setMoreFilters((v) => !v)}>
            {moreFilters ? "Masquer les filtres" : "Plus de filtres"}
          </button>
          <Field label="Statut">
            {(p) => (
              <select {...p} className="select select-compact" value={statusParam ?? ""} onChange={(e) => setStatusParam(e.target.value || null)}>
                <option value="">Tous</option>
                <option value="RECEIVED,ASSIGNED,OUT_FOR_DELIVERY,FAILED_ATTEMPT">En cours (tous)</option>
                {reference.statuses.map((s) => <option key={s.code} value={s.code}>{s.label}</option>)}
              </select>
            )}
          </Field>
          <Field label="Secteur">
            {(p) => (
              <select {...p} className="select select-compact" value={filters.sector_id} onChange={(e) => setFilter("sector_id", e.target.value)}>
                <option value="">Tous</option>
                {sectors.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            )}
          </Field>
          <Field label="Vendeur">
            {(p) => (
              <select {...p} className="select select-compact" value={filters.seller_id} onChange={(e) => setFilter("seller_id", e.target.value)}>
                <option value="">Tous</option>
                {reference.sellers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            )}
          </Field>
          <Field label="Livreur">
            {(p) => (
              <select {...p} className="select select-compact" value={filters.courier_id} onChange={(e) => setFilter("courier_id", e.target.value)}>
                <option value="">Tous</option>
                {couriers.map((c) => <option key={c.id} value={c.id}>{c.display_name}</option>)}
              </select>
            )}
          </Field>
          <Field label="Catégorie">
            {(p) => (
              <select {...p} className="select select-compact" value={filters.category} onChange={(e) => setFilter("category", e.target.value)}>
                <option value="">Toutes</option>
                {reference.categories.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
              </select>
            )}
          </Field>
          <label className="row small check-inline">
            <input type="checkbox" checked={allDates} onChange={(e) => setAllDates(e.target.checked)} />
            Toutes les dates
          </label>
        </form>
        <DataTable
          caption="Liste des colis"
          columns={columns}
          rows={data?.items}
          rowKey={(p) => p.id}
          loading={loading}
          error={error}
          onRetry={reload}
          sort={sort}
          onSort={setSort}
          onRowClick={(p) => setSelected(p.id)}
          rowLabel={(p) => `Ouvrir le colis ${p.tracking_code}`}
        />
        {data && data.total > 0 ? <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onPage={setPage} label="colis" /> : null}
      </Panel>
      {data && !allDates ? <p className="tiny">{`Période du filtre global appliquée (${fmtInt(data.total)} colis). Cochez « Toutes les dates » pour chercher dans tout l'historique.`}</p> : null}
      <ParcelDrawer parcelId={selected} onClose={() => setSelected(null)} onChanged={reload} />
      <CreateParcelDialog
        open={dialog === "create"}
        onClose={() => setDialog(null)}
        onCreated={(id) => {
          setDialog(null);
          reload();
          setSelected(id);
        }}
      />
      <ReceiveDialog open={dialog === "receive"} onClose={() => setDialog(null)} onDone={reload} />
      <ImportDialog open={dialog === "import"} onClose={() => setDialog(null)} onDone={reload} />
    </>
  );
}
