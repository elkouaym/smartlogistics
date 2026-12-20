import { useState, type FormEvent } from "react";

import { useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { Link } from "../app/router";
import { useTheme, type ThemeChoice } from "../app/theme";
import { ConfirmDialog } from "../components/Dialog";
import { Button, Callout, Field, LinkButton, PageHeader, Panel, Segmented } from "../components/ui";
import { api, ApiError, downloadHref } from "../lib/api";
import { fmtDate } from "../lib/format";

const PHONE = /^\+?[0-9][0-9 .-]{7,19}$/;

function PrivacyPanel() {
  const [phone, setPhone] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<number | null>(null);

  const ask = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setResult(null);
    if (!PHONE.test(phone.trim())) {
      setError("Numéro invalide (exemple : +212 6 12 34 56 78).");
      return;
    }
    setError(null);
    setConfirm(true);
  };

  const run = async () => {
    setBusy(true);
    try {
      const data = await api<{ anonymized: number }>("/privacy/anonymize", { method: "POST", body: { recipient_phone: phone.trim() } });
      setResult(data.anonymized);
      setPhone("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "L'anonymisation a échoué.");
    } finally {
      setBusy(false);
      setConfirm(false);
    }
  };

  return (
    <Panel title="Demande de suppression d'un destinataire" description="Droit d'opposition et de suppression (loi 09-08) : le nom, le téléphone et l'adresse sont remplacés sur tous ses colis. Les statistiques restent justes.">
      <form className="stack" onSubmit={ask} noValidate>
        <div className="form-grid">
          <Field label="Téléphone du destinataire" error={error ?? undefined} hint="Le numéro n'est pas conservé dans le journal d'audit.">
            {(p) => <input {...p} className="input" type="tel" autoComplete="off" value={phone} onChange={(e) => setPhone(e.target.value)} />}
          </Field>
        </div>
        {result !== null ? (
          <Callout tone={result ? "good" : "neutral"} icon={result ? "good" : "info"}>
            {result ? `${result} colis anonymisé(s).` : "Aucun colis ne correspond à ce numéro."}
          </Callout>
        ) : null}
        <div className="row">
          <Button type="submit" variant="danger" icon="shield">Anonymiser</Button>
        </div>
      </form>
      <ConfirmDialog open={confirm} title="Anonymiser ce destinataire ?" confirmLabel="Anonymiser définitivement" danger busy={busy} onConfirm={() => void run()} onClose={() => setConfirm(false)}>
        <p>Les données personnelles de ce destinataire seront effacées de tous ses colis. Cette action est irréversible.</p>
      </ConfirmDialog>
    </Panel>
  );
}

export function SettingsPage() {
  const user = useUser();
  const reference = useReference();
  const { query, range } = useFilters();
  const { theme, setTheme } = useTheme();
  return (
    <>
      <PageHeader title="Paramètres" description="Compte, affichage, exports et données personnelles." />
      <div className="grid-2">
        <Panel title="Votre compte">
          <dl className="kv">
            <dt>Nom</dt><dd>{user.full_name}</dd>
            <dt>Adresse e-mail</dt><dd>{user.email}</dd>
            <dt>Rôle</dt><dd>{user.role_label}</dd>
            <dt>Agence</dt><dd>{user.agency_name ?? "Toutes (administration)"}</dd>
            <dt>Données financières</dt><dd>{user.can_see_finance ? "Visibles" : "Non visibles pour ce rôle"}</dd>
          </dl>
        </Panel>
        <Panel title="Affichage" description="Le choix est enregistré sur cet appareil uniquement.">
          <div className="stack">
            <span className="field-label" id="theme-label">Thème</span>
            <Segmented<ThemeChoice>
              label="Thème"
              value={theme}
              onChange={setTheme}
              options={[
                { id: "system", label: "Comme l'appareil" },
                { id: "light", label: "Clair" },
                { id: "dark", label: "Sombre" },
              ]}
            />
          </div>
        </Panel>
      </div>
      <Panel title="Exports" description={`Période du filtre : du ${fmtDate(range.from)} au ${fmtDate(range.to)}.`}>
        <div className="row">
          <LinkButton href={downloadHref("/exports/report.pdf", query)} icon="file" download>Rapport de synthèse (PDF)</LinkButton>
          <LinkButton href={downloadHref("/exports/performance.xlsx", { ...query, dimension: "courier" })} icon="table" download>Livreurs (Excel)</LinkButton>
          <LinkButton href={downloadHref("/exports/performance.xlsx", { ...query, dimension: "seller" })} icon="table" download>Vendeurs (Excel)</LinkButton>
        </div>
      </Panel>
      {user.role === "ADMIN" ? <PrivacyPanel /> : null}
      {reference.demo_mode ? (
        <Callout icon="info" title="Mode démonstration">
          Toutes les données (vendeurs, destinataires, montants) sont fictives et générées automatiquement. Voir la <Link to="/confidentialite">politique de confidentialité</Link>.
        </Callout>
      ) : null}
    </>
  );
}
