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

  return (
    <div className="login">
      <div className="login-side">
        <div className="row" style={{ gap: 12 }}>
          <span className="brand-mark"><BrandMark size={32} /></span>
          <span className="brand-name">SmartLogistics</span>
        </div>
        <div className="stack login-side-body" style={{ gap: 20 }}>
          <h1>Livraisons, retours et caisse, agence par agence.</h1>
          <p>Suivez chaque colis payé à la livraison, préparez les tournées, rapprochez la caisse des livreurs et comprenez d'où viennent les retours.</p>
          <div className="login-scene-slot"><LoginScene /></div>
          <div className="login-label" aria-label="Seuils de pilotage utilisés">
            <div>
              <div className="k">Livraison visée</div>
              <div className="v">&gt; 75 %</div>
            </div>
            <div>
              <div className="k">Retours tolérés</div>
              <div className="v">&lt; 10 %</div>
            </div>
            <div>
              <div className="k">Réponse aux réclamations</div>
              <div className="v">48 h</div>
            </div>
          </div>
        </div>
        <p className="small">Projet de démonstration : toutes les données sont fictives. <Link to="/presentation" className="login-pres-link">Découvrir le projet</Link></p>
      </div>
      <main className="login-main" id="main">
        <div className="login-card">
          <div className="stack" style={{ gap: 6 }}>
            <h2 id="page-title" tabIndex={-1} style={{ fontSize: 24 }}>Connexion</h2>
            {meta?.demo_mode ? <p className="muted">Choisissez un profil pour découvrir l'application, ou connectez-vous avec vos identifiants.</p> : null}
          </div>
          {meta?.demo_mode && meta.demo_accounts.length ? (
            <div className="demo-accounts" role="group" aria-label="Comptes de démonstration">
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
          {meta?.demo_mode ? <div className="divider">ou avec vos identifiants</div> : null}
          <form className="stack" onSubmit={submit} noValidate>
            <Field label="Adresse e-mail">
              {(p) => <input {...p} className="input" type="email" autoComplete="username" value={email} onChange={(e) => setEmail(e.target.value)} />}
            </Field>
            <Field label="Mot de passe">
              {(p) => <input {...p} className="input" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} />}
            </Field>
            {error ? <Callout tone="crit" icon="alert">{error}</Callout> : null}
            <Button type="submit" variant="primary" busy={busy === "form"} disabled={busy !== null && busy !== "form"}>Se connecter</Button>
          </form>
          <nav className="row small" aria-label="Informations légales" style={{ gap: 16 }}>
            <Link to="/confidentialite">Confidentialité</Link>
            <Link to="/conditions">Conditions d'utilisation</Link>
            <Link to="/mentions-legales">Mentions légales</Link>
          </nav>
        </div>
      </main>
    </div>
  );
}
