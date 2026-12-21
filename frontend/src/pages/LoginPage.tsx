import { useEffect, useState, type FormEvent } from "react";

import { useAuth } from "../app/auth";
import { Link } from "../app/router";
import { BrandMark, Icon } from "../components/Icon";
import { LoginScene } from "../components/LoginScene";
import { Button, Callout, Field } from "../components/ui";
import { api, ApiError } from "../lib/api";
import type { Meta } from "../lib/types";

export function LoginPage() {
  const { login, demoLogin } = useAuth();
  const [meta, setMeta] = useState<Meta | null>(null);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [showPw, setShowPw] = useState(false);

  useEffect(() => {
    document.title = "Connexion — SmartLogistics";
    api<Meta>("/meta")
      .then(setMeta)
      .catch(() => setMeta({ demo_mode: false, demo_accounts: [] }));
  }, []);

  const run = async (key: string, action: () => Promise<void>) => {
    setBusy(key);
    setError(null);
    try {
      await action();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Connexion impossible pour le moment.");
      setBusy(null);
    }
  };

  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!email.trim() || !password) {
      setError("Saisissez votre adresse e-mail et votre mot de passe.");
      return;
    }
    void run("form", () => login(email.trim(), password));
  };

  const demo = Boolean(meta?.demo_mode && meta.demo_accounts.length);
  const formOpen = showForm || !demo;

  return (
    <div className="login">
      <div className="login-side">
        <div className="login-top">
          <div className="row" style={{ gap: 12 }}>
            <span className="brand-mark"><BrandMark size={32} /></span>
            <span className="brand-name">SmartLogistics</span>
          </div>
          <Link to="/presentation" className="login-pres-link">Découvrir le projet</Link>
        </div>
        <div className="stack login-side-body" style={{ gap: 20 }}>
          <h1>Livraisons, retours et caisse, agence par agence.</h1>
          <p>Suivez chaque colis payé à la livraison, préparez les tournées et comprenez d'où viennent les retours.</p>
          <div className="login-scene-slot">
            <LoginScene />
            <ul className="login-chips" aria-label="Seuils de pilotage utilisés">
              <li><span className="k">Livraison visée</span><span className="v">&gt; 75 %</span></li>
              <li><span className="k">Retours tolérés</span><span className="v">&lt; 10 %</span></li>
              <li><span className="k">Réponse aux réclamations</span><span className="v">48 h</span></li>
            </ul>
          </div>
        </div>
        <ul className="login-trust">
          <li>Données fictives</li>
          <li>Aucun traceur</li>
          <li>Code ouvert sur GitHub</li>
        </ul>
      </div>
      <main className="login-main" id="main">
        <div className="login-card">
          <div className="stack" style={{ gap: 6 }}>
            <h2 id="page-title" tabIndex={-1} style={{ fontSize: 24 }}>Connexion</h2>
            <p className="muted">{demo ? "Essayez l'application avec un profil de démonstration, sans mot de passe." : "Connectez-vous avec vos identifiants."}</p>
          </div>
          {demo && meta ? (
            <div className="demo-accounts" role="group" aria-label="Profils de démonstration">
              {meta.demo_accounts.map((account) => (
                <button
                  key={account.email}
                  type="button"
                  className="demo-account"
                  disabled={busy !== null}
                  onClick={() => void run(account.email, () => demoLogin(account.email))}
                >
                  <span>
                    <strong style={{ display: "block" }}>{account.label}</strong>
                    <span className="tiny">{busy === account.email ? "Connexion…" : account.description}</span>
                  </span>
                  <Icon name="chevronRight" size={18} />
                </button>
              ))}
            </div>
          ) : null}
          {demo ? (
            <>
              <div className="divider">ou</div>
              <button type="button" className="login-disclose" aria-expanded={formOpen} aria-controls="login-form" onClick={() => setShowForm((v) => !v)}>
                Se connecter avec une adresse e-mail
                <span aria-hidden="true">{formOpen ? "−" : "+"}</span>
              </button>
            </>
          ) : null}
          {error && !formOpen ? <Callout tone="crit" icon="alert">{error}</Callout> : null}
          {formOpen ? (
            <form id="login-form" className="stack" onSubmit={submit} noValidate>
              <Field label="Adresse e-mail">
                {(p) => <input {...p} className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />}
              </Field>
              <Field label="Mot de passe">
                {(p) => (
                  <div className="pw">
                    <input {...p} className="input" type={showPw ? "text" : "password"} autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />
                    <button type="button" className="pw-toggle" aria-pressed={showPw} onClick={() => setShowPw((v) => !v)}>{showPw ? "Masquer" : "Afficher"}</button>
                  </div>
                )}
              </Field>
              {error ? <Callout tone="crit" icon="alert">{error}</Callout> : null}
              <Button type="submit" variant="primary" busy={busy === "form"} disabled={busy !== null && busy !== "form"}>Se connecter</Button>
            </form>
          ) : null}
          <p className="small login-legal">
            En continuant, vous acceptez les <Link to="/conditions">conditions d'utilisation</Link> et la <Link to="/confidentialite">politique de confidentialité</Link>.{" "}
            <Link to="/mentions-legales">Mentions légales</Link>
          </p>
        </div>
      </main>
    </div>
  );
}
