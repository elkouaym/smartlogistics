// Agency expenses (salaries, rent, fuel…): they feed the cost per delivery and the seller margins.
import { useEffect, useState, type FormEvent } from "react";

import { useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { BarList } from "../components/charts/BarList";
import { DataTable, type Column } from "../components/DataTable";
import { ConfirmDialog, Dialog } from "../components/Dialog";
import { useToast } from "../components/Toast";
import { Button, Callout, EmptyState, Field, PageHeader, Pagination, Panel, SkeletonLines } from "../components/ui";
import { api, ApiError, fieldErrors, useApi } from "../lib/api";
import { fmtDate, fmtMad, fmtMadRound } from "../lib/format";
import type { Expense, ExpensesPage as ExpensesResponse } from "../lib/types";

function parseMad(text: string): number | null {
  const clean = text.replace(/\s/g, "").replace(",", ".");
  if (!/^\d+(\.\d{1,2})?$/.test(clean)) return null;
  return Math.round(Number(clean) * 100);
}

function AddExpenseDialog({ open, onClose, onSaved }: { open: boolean; onClose: () => void; onSaved: () => void }) {
  const reference = useReference();
  const user = useUser();
  const { agencyId } = useFilters();
  const toast = useToast();
  const initialAgency = String(user.agency_id ?? agencyId ?? "");
  const [form, setForm] = useState({ agency_id: initialAgency, category: "", amount: "", spent_on: reference.today, description: "" });
  const [errors, setErrors] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form, value: string) => setForm((f) => ({ ...f, [key]: value }));

  useEffect(() => {
    if (open) setForm((f) => ({ ...f, agency_id: f.agency_id || initialAgency }));
  }, [open, initialAgency]);

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const amount = parseMad(form.amount);
    const local: Record<string, string> = {};
    if (!form.agency_id) local.agency_id = "Choisissez l'agence.";
    if (!form.category) local.category = "Choisissez la catégorie.";
    if (amount === null || amount <= 0) local.amount_cents = "Montant invalide (exemple : 1250,50).";
    if (!form.spent_on) local.spent_on = "Indiquez la date.";
    else if (form.spent_on > reference.today) local.spent_on = "La date ne peut pas être dans le futur.";
    if (form.description.trim().length < 3) local.description = "Ajoutez un libellé (3 caractères minimum).";
    setErrors(local);
    if (Object.keys(local).length) return;
    setBusy(true);
    try {
      await api<Expense>("/expenses", {
        method: "POST",
        body: { agency_id: Number(form.agency_id), category: form.category, amount_cents: amount, spent_on: form.spent_on, description: form.description.trim() },
      });
      toast({ tone: "good", title: "Dépense enregistrée", description: fmtMad(amount) });
      setForm({ agency_id: initialAgency, category: "", amount: "", spent_on: reference.today, description: "" });
      onSaved();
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
      title="Nouvelle dépense"
      description="Les charges mensuelles (loyer, salaires) sont réparties au prorata des jours de la période analysée."
      footer={
        <>
          <Button onClick={onClose}>Annuler</Button>
          <Button type="submit" form="add-expense" variant="primary" busy={busy}>Enregistrer la dépense</Button>
        </>
      }
    >
      <form id="add-expense" className="form-grid" onSubmit={submit} noValidate>
        <Field label="Agence" error={errors.agency_id}>
          {(p) => (
            <select {...p} className="select" value={form.agency_id} disabled={user.role !== "ADMIN"} onChange={(e) => set("agency_id", e.target.value)}>
              <option value="">Choisir…</option>
              {reference.agencies.map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}
            </select>
          )}
        </Field>
        <Field label="Catégorie" error={errors.category}>
          {(p) => (
            <select {...p} className="select" value={form.category} onChange={(e) => set("category", e.target.value)}>
              <option value="">Choisir…</option>
              {reference.expense_categories.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
            </select>
          )}
        </Field>
        <Field label="Montant (DH)" error={errors.amount_cents}>
          {(p) => <input {...p} className="input" inputMode="decimal" autoComplete="off" value={form.amount} onChange={(e) => set("amount", e.target.value)} />}
        </Field>
        <Field label="Date" error={errors.spent_on}>
          {(p) => <input {...p} className="input" type="date" max={reference.today} value={form.spent_on} onChange={(e) => set("spent_on", e.target.value)} />}
        </Field>
        <Field label="Libellé" error={errors.description} className="span-2">
          {(p) => <input {...p} className="input" maxLength={200} value={form.description} onChange={(e) => set("description", e.target.value)} />}
        </Field>
        {errors.form ? <div className="span-2"><Callout tone="crit" icon="alert">{errors.form}</Callout></div> : null}
      </form>
    </Dialog>
  );
}

export function ExpensesPage() {
  const user = useUser();
  const { query, range } = useFilters();
  const reference = useReference();
  const toast = useToast();
  const [category, setCategory] = useState("");
  const [page, setPage] = useState(1);
  const [adding, setAdding] = useState(false);
  const [deleting, setDeleting] = useState<Expense | null>(null);
  const [busy, setBusy] = useState(false);
  const { data, error, loading, reload } = useApi<ExpensesResponse>(user.can_see_finance ? "/expenses" : null, { ...query, category, page, page_size: 20 });
  useEffect(() => setPage(1), [query, category]);

  if (!user.can_see_finance) {
    return (
      <>
        <PageHeader title="Dépenses" />
        <Panel><EmptyState title="Accès réservé" icon="shield">Les données financières sont réservées aux responsables d'agence et aux administrateurs.</EmptyState></Panel>
      </>
    );
  }

  const remove = async () => {
    if (!deleting) return;
    setBusy(true);
    try {
      await api(`/expenses/${deleting.id}`, { method: "DELETE" });
      toast({ tone: "good", title: "Dépense supprimée", description: deleting.description });
      reload();
    } catch (err) {
      toast({ tone: "crit", title: "Suppression impossible", description: err instanceof ApiError ? err.message : undefined });
    } finally {
      setBusy(false);
      setDeleting(null);
    }
  };

  const columns: Column<Expense>[] = [
    { key: "date", header: "Date", render: (e) => fmtDate(e.spent_on) },
    { key: "agency", header: "Agence", render: (e) => e.agency_name },
    { key: "category", header: "Catégorie", render: (e) => e.category_label },
    { key: "description", header: "Libellé", render: (e) => <><div>{e.description}</div>{e.created_by_name ? <div className="cell-sub">{`saisie par ${e.created_by_name}`}</div> : null}</> },
    { key: "amount", header: "Montant", numeric: true, render: (e) => fmtMad(e.amount_cents) },
    { key: "actions", header: "Actions", render: (e) => <Button size="sm" variant="ghost" icon="trash" onClick={() => setDeleting(e)}>Supprimer</Button> },
  ];

  return (
    <>
      <PageHeader
        title="Dépenses"
        description={`Dépenses datées du ${fmtDate(range.from)} au ${fmtDate(range.to)}. Elles servent au calcul du coût par colis livré et de la marge par vendeur.`}
        actions={<Button variant="primary" icon="plus" onClick={() => setAdding(true)}>Nouvelle dépense</Button>}
      />
      <div className="grid-3-1">
        <Panel flush>
          <div className="filters">
            <Field label="Catégorie">
              {(p) => (
                <select {...p} className="select select-compact" value={category} onChange={(e) => setCategory(e.target.value)}>
                  <option value="">Toutes</option>
                  {reference.expense_categories.map((c) => <option key={c.code} value={c.code}>{c.label}</option>)}
                </select>
              )}
            </Field>
          </div>
          <DataTable caption="Liste des dépenses" columns={columns} rows={data?.items} rowKey={(e) => e.id} loading={loading} error={error} onRetry={reload} />
          {data && data.total > 0 ? <Pagination page={data.page} totalPages={data.total_pages} total={data.total} onPage={setPage} label="dépenses" /> : null}
        </Panel>
        <Panel title="Répartition" description={data ? `Total : ${fmtMad(data.total_cents)}` : undefined}>
          {!data ? (
            <SkeletonLines />
          ) : data.totals.length ? (
            <BarList
              caption="Dépenses par catégorie"
              valueHeader="Montant"
              items={data.totals.map((t) => ({ key: t.category, label: t.category_label, value: t.amount_cents, display: fmtMadRound(t.amount_cents) }))}
            />
          ) : (
            <EmptyState title="Aucune dépense" icon="receipt">Aucune dépense saisie sur la période.</EmptyState>
          )}
        </Panel>
      </div>
      <AddExpenseDialog
        open={adding}
        onClose={() => setAdding(false)}
        onSaved={() => {
          setAdding(false);
          reload();
        }}
      />
      <ConfirmDialog open={deleting !== null} title="Supprimer cette dépense ?" confirmLabel="Supprimer" danger busy={busy} onConfirm={() => void remove()} onClose={() => setDeleting(null)}>
        <p>{deleting ? `« ${deleting.description} » (${fmtMad(deleting.amount_cents)}) sera supprimée. Les indicateurs financiers seront recalculés.` : ""}</p>
      </ConfirmDialog>
    </>
  );
}
