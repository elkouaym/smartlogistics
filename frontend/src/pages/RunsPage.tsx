// Daily planning: parcels ready to go out, grouped by district, with a suggested courier per district.
import { useEffect, useMemo, useState } from "react";

import { useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { Link, useSearchParam } from "../app/router";
import { useToast } from "../components/Toast";
import { Button, Callout, Chip, EmptyState, ErrorState, Field, PageHeader, Panel, ParcelStatusChip, RunStatusChip, SkeletonLines, cx } from "../components/ui";
import { api, ApiError, useApi } from "../lib/api";
import { fmtDayLong, fmtInt, fmtMad } from "../lib/format";
import type { Planning, Run, RunDetail } from "../lib/types";

function CapacityBar({ used, capacity, label }: { used: number; capacity: number; label: string }) {
  const share = capacity ? Math.min(1, used / capacity) : 0;
  return (
    <div className="stack" style={{ gap: 4 }}>
      <div className="spread small">
        <span className="muted">{label}</span>
        <span className="num">{`${fmtInt(used)} / ${fmtInt(capacity)}`}</span>
      </div>
      <div
        className={cx("capacity", used > capacity && "over")}
        role="meter"
        aria-label={label}
        aria-valuemin={0}
        aria-valuemax={capacity}
        aria-valuenow={Math.min(used, capacity)}
        aria-valuetext={`${used} colis sur ${capacity}`}
      >
        <span style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  );
}

function RunCard({ run }: { run: Run }) {
  return (
    <Link to={`/tournees/${run.id}`} className="run-card">
      <div className="spread">
        <strong>{run.courier.name}</strong>
        <RunStatusChip status={run.status} label={run.status_label} />
      </div>
      <span className="tiny">{`${run.courier.vehicle_label} · ${run.agency.name}`}</span>
      <CapacityBar used={run.parcel_count} capacity={run.courier.capacity} label="Colis chargés" />
      {run.status === "CLOSED" ? (
        <span className="small">
          {`${fmtInt(run.delivered)} livrés, ${fmtInt(run.failed)} échecs, ${fmtInt(run.refused)} refus`}
          {run.cash_gap_cents ? (
            <span className="row" style={{ marginTop: 4 }}>
              <Chip tone={run.cash_gap_cents < 0 ? "crit" : "warn"} icon="cash">{`Écart de caisse ${fmtMad(run.cash_gap_cents)}`}</Chip>
            </span>
          ) : null}
        </span>
      ) : (
        <span className="small muted">{`${fmtMad(run.cod_total_cents)} à encaisser`}</span>
      )}
    </Link>
  );
}

function AgencyPicker() {
  const reference = useReference();
  const { setAgencyId } = useFilters();
  return (
    <Panel>
      <EmptyState title="Choisissez une agence" icon="agency">
        Les tournées se planifient agence par agence. Vous pouvez aussi changer d'agence dans la barre du haut.
      </EmptyState>
      <div className="row" style={{ justifyContent: "center", paddingBottom: 16 }}>
        {reference.agencies.map((a) => (
          <Button key={a.id} onClick={() => setAgencyId(a.id)}>{a.name}</Button>
        ))}
      </div>
    </Panel>
  );
}

export function RunsPage() {
  const user = useUser();
  const reference = useReference();
  const { agencyId: filterAgency, setAgencyId } = useFilters();
  const toast = useToast();
  const [dateParam, setDateParam] = useSearchParam("date");
  const date = dateParam && /^\d{4}-\d{2}-\d{2}$/.test(dateParam) ? dateParam : reference.today;
  const agencyId = user.role === "ADMIN" ? filterAgency : user.agency_id;
  const { data, error, loading, reload } = useApi<Planning>(agencyId ? "/runs/planning" : null, { date, agency_id: agencyId });

  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [courierId, setCourierId] = useState<string>("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ message: string; items: string[] } | null>(null);

  useEffect(() => {
    setSelected(new Set());
    setCourierId("");
    setProblem(null);
  }, [date, agencyId]);

  // A network-wide admin has no agency yet: open the first one instead of an empty page (still changeable in the top bar).
  useEffect(() => {
    if (user.role === "ADMIN" && filterAgency === null && reference.agencies.length > 0) setAgencyId(reference.agencies[0]!.id);
  }, [user.role, filterAgency, reference.agencies, setAgencyId]);

  const readOnly = date < reference.today;
  const courier = data?.couriers.find((c) => String(c.id) === courierId);
  const existingRun = data?.runs.find((r) => String(r.courier.id) === courierId);
  const totalCandidates = useMemo(() => data?.groups.reduce((n, g) => n + g.parcels.length, 0) ?? 0, [data]);
  const selectedCod = useMemo(() => {
    let sum = 0;
    data?.groups.forEach((g) => g.parcels.forEach((p) => (selected.has(p.id) ? (sum += p.cod_amount_cents) : undefined)));
    return sum;
  }, [data, selected]);

  const toggle = (id: number) =>
    setSelected((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const selectGroup = (ids: number[], suggested: number | null) => {
    setSelected((current) => {
      const next = new Set(current);
      const all = ids.every((id) => next.has(id));
      ids.forEach((id) => (all ? next.delete(id) : next.add(id)));
      return next;
    });
    if (!courierId && suggested) setCourierId(String(suggested));
  };

  const create = async () => {
    if (!courier || selected.size === 0) return;
    setBusy(true);
    setProblem(null);
    try {
      const result = await api<RunDetail>("/runs", {
        method: "POST",
        body: { courier_id: courier.id, run_date: date, parcel_ids: [...selected] },
      });
      toast({ tone: "good", title: existingRun ? "Colis ajoutés à la tournée" : "Tournée créée", description: `${result.run.courier.name} — ${result.run.parcel_count} colis` });
      setSelected(new Set());
      reload();
    } catch (err) {
      if (err instanceof ApiError) {
        const items = Array.isArray(err.details)
          ? (err.details as { tracking_code?: string; message?: string }[]).map((d) => `${d.tracking_code ?? "Colis"} : ${d.message ?? ""}`)
          : [];
        setProblem({ message: err.message, items });
      } else setProblem({ message: "La tournée n'a pas pu être créée.", items: [] });
    } finally {
      setBusy(false);
    }
  };

  const projected = (courier?.planned ?? 0) + selected.size;

  return (
    <>
      <PageHeader
        title="Tournées"
        description="Préparez les tournées du jour : choisissez les colis d'un ou plusieurs secteurs, puis le livreur. La capacité du véhicule est vérifiée."
        actions={
          <Field label="Jour" className="field-inline">
            {(p) => <input {...p} className="input input-compact" type="date" value={date} onChange={(e) => setDateParam(e.target.value || null)} />}
          </Field>
        }
      />
      {!agencyId ? (
        <AgencyPicker />
      ) : error ? (
        <ErrorState error={error} onRetry={reload} />
      ) : !data ? (
        <Panel><SkeletonLines lines={6} /></Panel>
      ) : (
        <>
          <Panel title={`Tournées du ${fmtDayLong(data.date)}`} description={data.runs.length ? `${data.runs.length} tournée(s)` : undefined}>
            {data.runs.length === 0 ? (
              <EmptyState title="Aucune tournée ce jour-là" icon="truck">{readOnly ? "Aucune tournée n'a été enregistrée." : "Sélectionnez des colis ci-dessous pour en créer une."}</EmptyState>
            ) : (
              <div className="run-cards">
                {data.runs.map((run) => <RunCard key={run.id} run={run} />)}
              </div>
            )}
          </Panel>

          {readOnly ? (
            <Callout icon="clock">Journée passée : la planification n'est possible que pour aujourd'hui et les jours suivants.</Callout>
          ) : (
            <div className="plan-layout">
              <Panel
                title="Colis à planifier"
                description={`${fmtInt(totalCandidates)} colis reçus en agence ou à représenter, regroupés par secteur.`}
                flush
              >
                {data.groups.length === 0 ? (
                  <EmptyState title="Rien à planifier" icon="good">Tous les colis reçus sont déjà dans une tournée.</EmptyState>
                ) : (
                  <div className="stack" style={{ gap: 0, padding: "0 16px 16px" }}>
                    {data.groups.map((group) => {
                      const ids = group.parcels.map((p) => p.id);
                      const suggestion = data.couriers.find((c) => c.id === group.suggested_courier_id);
                      const allChecked = ids.every((id) => selected.has(id));
                      return (
                        <section key={group.sector.id} className="sector-group" aria-label={`Secteur ${group.sector.name}`}>
                          <div className="sector-head">
                            <div>
                              <h3>{group.sector.name}</h3>
                              <span className="tiny">{`${group.parcels.length} colis`}{suggestion ? ` · livreur suggéré : ${suggestion.name}` : " · aucun livreur disponible pour ce secteur"}</span>
                            </div>
                            <Button size="sm" onClick={() => selectGroup(ids, group.suggested_courier_id)}>
                              {allChecked ? "Tout désélectionner" : "Tout sélectionner"}
                            </Button>
                          </div>
                          {group.parcels.map((p) => (
                            <label key={p.id} className="check-row">
                              <input type="checkbox" checked={selected.has(p.id)} onChange={() => toggle(p.id)} />
                              <span className="grow">
                                <span className="code">{p.tracking_code}</span>
                                <span className="tiny" style={{ display: "block" }}>{p.seller_name}</span>
                              </span>
                              <span className="row" style={{ justifyContent: "flex-end" }}>
                                {p.status === "FAILED_ATTEMPT" ? <ParcelStatusChip status={p.status} label={`Tentative ${p.attempts + 1} sur 3`} /> : null}
                                <span className="num small">{fmtMad(p.cod_amount_cents)}</span>
                              </span>
                            </label>
                          ))}
                        </section>
                      );
                    })}
                  </div>
                )}
              </Panel>

              <Panel title={existingRun ? "Compléter la tournée" : "Nouvelle tournée"} className="plan-aside">
                <div className="stack">
                  <Field label="Livreur" hint="Charge déjà planifiée / capacité du véhicule">
                    {(p) => (
                      <select {...p} className="select" value={courierId} onChange={(e) => setCourierId(e.target.value)}>
                        <option value="">Choisir…</option>
                        {data.couriers.map((c) => (
                          <option key={c.id} value={c.id} disabled={!c.available}>
                            {c.available ? `${c.name} — ${c.vehicle_label}, ${c.planned}/${c.capacity}` : `${c.name} — tournée déjà partie`}
                          </option>
                        ))}
                      </select>
                    )}
                  </Field>
                  {courier ? (
                    <>
                      <CapacityBar used={projected} capacity={courier.capacity} label="Après ajout" />
                      {projected > courier.capacity ? (
                        <Callout tone="crit" icon="alert">{`Capacité dépassée de ${projected - courier.capacity} colis : retirez des colis ou choisissez un autre livreur.`}</Callout>
                      ) : null}
                      {courier.sector_ids.length ? (
                        <p className="tiny">
                          {"Secteurs habituels : "}
                          {reference.sectors.filter((s) => courier.sector_ids.includes(s.id)).map((s) => s.name).join(", ")}
                        </p>
                      ) : null}
                    </>
                  ) : null}
                  <dl className="kv">
                    <dt>Colis sélectionnés</dt>
                    <dd className="num" style={{ textAlign: "left" }}>{fmtInt(selected.size)}</dd>
                    <dt>À encaisser</dt>
                    <dd className="num" style={{ textAlign: "left" }}>{fmtMad(selectedCod)}</dd>
                  </dl>
                  {problem ? (
                    <Callout tone="crit" icon="alert" title={problem.message}>
                      {problem.items.length ? (
                        <ul className="small" style={{ margin: 0, paddingLeft: 18 }}>
                          {problem.items.slice(0, 8).map((item) => <li key={item}>{item}</li>)}
                        </ul>
                      ) : null}
                    </Callout>
                  ) : null}
                  <Button
                    variant="primary"
                    icon="truck"
                    busy={busy}
                    disabled={!courier || selected.size === 0 || projected > (courier?.capacity ?? 0) || loading}
                    onClick={() => void create()}
                  >
                    {existingRun ? (selected.size ? `Ajouter ${selected.size} colis` : "Ajouter des colis") : "Créer la tournée"}
                  </Button>
                  {!courier || selected.size === 0 ? (
                    <p className="tiny">Sélectionnez au moins un colis et un livreur.</p>
                  ) : null}
                </div>
              </Panel>
            </div>
          )}
        </>
      )}
    </>
  );
}
