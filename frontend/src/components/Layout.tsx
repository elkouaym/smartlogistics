// Application shell: sidebar navigation, top bar with the global filters, footer with legal links.
import { useEffect, useRef, useState, type ReactNode } from "react";

import { useAuth, useUser } from "../app/auth";
import { useFilters, useReference } from "../app/data";
import { Link, useRouter } from "../app/router";
import { useTheme, type ThemeChoice } from "../app/theme";
import { fmtDate, initials } from "../lib/format";
import { PRESETS, validRange, type PresetId } from "../lib/period";
import { Dialog } from "./Dialog";
import { BrandMark, Icon, type IconName } from "./Icon";
import { Button, Field, IconButton } from "./ui";

interface NavItem {
  to: string;
  label: string;
  icon: IconName;
}

const NAV: { title: string; finance?: boolean; items: NavItem[] }[] = [
  { title: "Pilotage", items: [{ to: "/", label: "Tableau de bord", icon: "dashboard" }, { to: "/analyse-retours", label: "Analyse des retours", icon: "scale" }] },
  {
    title: "Opérations",
    items: [
      { to: "/colis", label: "Colis", icon: "parcel" },
      { to: "/tournees", label: "Tournées", icon: "truck" },
      { to: "/reclamations", label: "Réclamations", icon: "claim" },
    ],
  },
  {
    title: "Réseau",
    items: [
      { to: "/livreurs", label: "Livreurs", icon: "courier" },
      { to: "/vendeurs", label: "Vendeurs", icon: "seller" },
      { to: "/agences", label: "Agences et secteurs", icon: "agency" },
    ],
  },
  { title: "Finances", finance: true, items: [{ to: "/depenses", label: "Dépenses", icon: "receipt" }] },
];

function isActive(path: string, to: string): boolean {
  return to === "/" ? path === "/" : path === to || path.startsWith(`${to}/`);
}

function Sidebar({ open, onNavigate }: { open: boolean; onNavigate: () => void }) {
  const user = useUser();
  const { logout } = useAuth();
  const { location } = useRouter();
  return (
    <aside className="sidebar" data-open={open} aria-label="Navigation principale">
      <Link to="/" className="brand">
        <span className="brand-mark"><BrandMark size={20} /></span>
        <span>
          <span className="brand-name">SmartLogistics</span>
          <span className="brand-sub" style={{ display: "block" }}>{user.agency_name ?? "Réseau complet"}</span>
        </span>
      </Link>
      <nav className="stack" style={{ gap: 18 }} onClick={onNavigate}>
        {NAV.filter((group) => !group.finance || user.can_see_finance).map((group) => (
          <div key={group.title} className="nav-group">
            <span className="nav-title">{group.title}</span>
            {group.items.map((item) => (
              <Link key={item.to} to={item.to} className="nav-link" ariaCurrent={isActive(location.path, item.to)}>
                <Icon name={item.icon} />
                {item.label}
              </Link>
            ))}
          </div>
        ))}
      </nav>
      <div className="sidebar-foot">
        <Link to="/parametres" className="nav-link" ariaCurrent={isActive(location.path, "/parametres")}>
          <Icon name="sliders" />
          Paramètres
        </Link>
        <div className="user-card">
          <span className="avatar" aria-hidden="true">{initials(user.full_name)}</span>
          <span className="grow small">
            <span style={{ display: "block", fontWeight: 500 }}>{user.role_label}</span>
            <span className="tiny" style={{ display: "block", overflow: "hidden", textOverflow: "ellipsis" }}>{user.email}</span>
          </span>
          <IconButton icon="logout" label="Se déconnecter" onClick={() => void logout()} />
        </div>
      </div>
    </aside>
  );
}

const THEME_NEXT: Record<ThemeChoice, ThemeChoice> = { system: "light", light: "dark", dark: "system" };
const THEME_LABEL: Record<ThemeChoice, string> = { system: "système", light: "clair", dark: "sombre" };
const THEME_ICON: Record<ThemeChoice, IconName> = { system: "monitor", light: "sun", dark: "moon" };

function PeriodControl() {
  const { range, setPreset, setCustom } = useFilters();
  const [open, setOpen] = useState(false);
  const [from, setFrom] = useState(range.from);
  const [to, setTo] = useState(range.to);
  const error = open ? validRange(from, to) : null;
  const customLabel = range.preset === "custom" ? `Du ${fmtDate(range.from)} au ${fmtDate(range.to)}` : "Période personnalisée…";
  return (
    <>
      <label className="sr-only" htmlFor="period">Période</label>
      <select
        id="period"
        className="select select-compact topbar-select"
        value={range.preset}
        onChange={(event) => {
          const value = event.target.value as PresetId;
          if (value === "custom") {
            setFrom(range.from);
            setTo(range.to);
            setOpen(true);
          } else setPreset(value);
        }}
      >
        {PRESETS.map((p) => (
          <option key={p.id} value={p.id}>{p.label}</option>
        ))}
        <option value="custom">{customLabel}</option>
      </select>
      <Dialog
        open={open}
        onClose={() => setOpen(false)}
        title="Période personnalisée"
        description="Les indicateurs portent sur les colis pris en charge entre ces deux dates (incluses)."
        footer={
          <>
            <Button onClick={() => setOpen(false)}>Annuler</Button>
            <Button
              variant="primary"
              disabled={Boolean(error)}
              onClick={() => {
                setCustom(from, to);
                setOpen(false);
              }}
            >
              Appliquer
            </Button>
          </>
        }
      >
        <div className="form-grid">
          <Field label="Du">{(p) => <input {...p} className="input" type="date" value={from} onChange={(e) => setFrom(e.target.value)} />}</Field>
          <Field label="Au" error={error ?? undefined}>{(p) => <input {...p} className="input" type="date" value={to} onChange={(e) => setTo(e.target.value)} />}</Field>
        </div>
      </Dialog>
    </>
  );
}

function Topbar({ onMenu }: { onMenu: () => void }) {
  const user = useUser();
  const reference = useReference();
  const { agencyId, setAgencyId } = useFilters();
  const { theme, setTheme } = useTheme();
  return (
    <header className="topbar">
      <span className="menu-btn">
        <IconButton icon="menu" label="Ouvrir le menu" onClick={onMenu} />
      </span>
      {reference.demo_mode ? <span className="demo-flag">Données de démonstration</span> : null}
      <div className="topbar-filters">
        <PeriodControl />
        {user.role === "ADMIN" ? (
          <>
            <label className="sr-only" htmlFor="agency">Agence</label>
            <select
              id="agency"
              className="select select-compact topbar-select"
              value={agencyId ?? ""}
              onChange={(event) => setAgencyId(event.target.value ? Number(event.target.value) : null)}
            >
              <option value="">Toutes les agences</option>
              {reference.agencies.map((a) => (
                <option key={a.id} value={a.id}>{a.name}</option>
              ))}
            </select>
          </>
        ) : null}
        <IconButton icon={THEME_ICON[theme]} label={`Thème ${THEME_LABEL[theme]} — passer au thème ${THEME_LABEL[THEME_NEXT[theme]]}`} onClick={() => setTheme(THEME_NEXT[theme])} />
      </div>
    </header>
  );
}

export function Footer() {
  return (
    <footer className="footer">
      <span>SmartLogistics — application de démonstration, données fictives.</span>
      <Link to="/confidentialite">Confidentialité</Link>
      <Link to="/conditions">Conditions d'utilisation</Link>
      <Link to="/mentions-legales">Mentions légales</Link>
    </footer>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const [menuOpen, setMenuOpen] = useState(false);
  const wasOpen = useRef(false);
  const { location } = useRouter();
  useEffect(() => setMenuOpen(false), [location.path]);
  useEffect(() => {
    if (menuOpen) {
      // Move focus into the drawer; Escape closes it and focus returns to the menu button.
      document.querySelector<HTMLElement>(".sidebar .nav-link")?.focus();
    } else if (wasOpen.current) {
      document.querySelector<HTMLElement>(".menu-btn button")?.focus();
    }
    wasOpen.current = menuOpen;
    if (!menuOpen) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [menuOpen]);
  return (
    <div className="shell">
      <a href="#main" className="skip-link">Aller au contenu</a>
      <Sidebar open={menuOpen} onNavigate={() => setMenuOpen(false)} />
      {menuOpen ? <div className="sidebar-scrim" onClick={() => setMenuOpen(false)} aria-hidden="true" /> : null}
      <div className="main-col">
        <Topbar onMenu={() => setMenuOpen(true)} />
        <main id="main" tabIndex={-1}>{children}</main>
        <Footer />
      </div>
    </div>
  );
}
