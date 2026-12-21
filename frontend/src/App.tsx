// Route table and the signed-in / signed-out split.
import { useEffect, type ReactNode } from "react";

import { AuthProvider, useAuth } from "./app/auth";
import { FiltersProvider, ReferenceProvider } from "./app/data";
import { Link, RouterProvider, matchPath, useRouter } from "./app/router";
import { ThemeProvider } from "./app/theme";
import { BrandMark } from "./components/Icon";
import { Footer, Shell } from "./components/Layout";
import { ToastProvider } from "./components/Toast";
import { EmptyState, PageHeader, Panel, SkeletonLines } from "./components/ui";
import { ClaimsPage } from "./pages/ClaimsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ExpensesPage } from "./pages/ExpensesPage";
import { LegalNoticePage, PrivacyPage, TermsPage } from "./pages/LegalPages";
import { LoginPage } from "./pages/LoginPage";
import { AgenciesPage, CouriersPage, SellersPage } from "./pages/NetworkPages";
import { ParcelsPage } from "./pages/ParcelsPage";
import { ReturnAnalysisPage } from "./pages/ReturnAnalysisPage";
import { PresentationPage } from "./pages/PresentationPage";
import { RunDetailPage } from "./pages/RunDetailPage";
import { RunsPage } from "./pages/RunsPage";
import { SettingsPage } from "./pages/SettingsPage";

interface Route {
  pattern: string;
  title: string;
  public?: boolean;
  render: (params: Record<string, string>) => ReactNode;
}

const ROUTES: Route[] = [
  { pattern: "/", title: "Tableau de bord", render: () => <DashboardPage /> },
  { pattern: "/colis", title: "Colis", render: () => <ParcelsPage /> },
  { pattern: "/tournees", title: "Tournées", render: () => <RunsPage /> },
  {
    pattern: "/tournees/:id",
    title: "Tournée",
    render: (p) => (/^\d+$/.test(p.id ?? "") ? <RunDetailPage key={p.id} id={Number(p.id)} /> : <NotFound />),
  },
  { pattern: "/reclamations", title: "Réclamations", render: () => <ClaimsPage /> },
  { pattern: "/analyse-retours", title: "Analyse des retours", render: () => <ReturnAnalysisPage /> },
  { pattern: "/livreurs", title: "Livreurs", render: () => <CouriersPage /> },
  { pattern: "/vendeurs", title: "Vendeurs", render: () => <SellersPage /> },
  { pattern: "/agences", title: "Agences et secteurs", render: () => <AgenciesPage /> },
  { pattern: "/depenses", title: "Dépenses", render: () => <ExpensesPage /> },
  { pattern: "/parametres", title: "Paramètres", render: () => <SettingsPage /> },
  { pattern: "/presentation", title: "Présentation", public: true, render: () => <PresentationPage /> },
  { pattern: "/confidentialite", title: "Confidentialité", public: true, render: () => <PrivacyPage /> },
  { pattern: "/conditions", title: "Conditions d'utilisation", public: true, render: () => <TermsPage /> },
  { pattern: "/mentions-legales", title: "Mentions légales", public: true, render: () => <LegalNoticePage /> },
];

function resolve(path: string): { route: Route | null; params: Record<string, string> } {
  const normalized = path.length > 1 ? path.replace(/\/+$/, "") : path;
  for (const route of ROUTES) {
    const params = matchPath(route.pattern, normalized);
    if (params) return { route, params };
  }
  return { route: null, params: {} };
}

function NotFound() {
  return (
    <>
      <PageHeader title="Page introuvable" />
      <Panel>
      <EmptyState title="Page introuvable" icon="search" action={<Link to="/" className="btn btn-secondary">Retour au tableau de bord</Link>}>
        L'adresse ne correspond à aucune page de SmartLogistics.
        </EmptyState>
      </Panel>
    </>
  );
}

function PublicShell({ children }: { children: ReactNode }) {
  return (
    <div className="public-shell">
      <a href="#main" className="skip-link">Aller au contenu</a>
      <header className="public-head">
        <Link to="/" className="brand" title="Retour à la connexion">
          <span className="brand-mark"><BrandMark size={32} /></span>
          <span className="brand-name">SmartLogistics</span>
        </Link>
        <Link to="/" className="btn btn-secondary">Se connecter</Link>
      </header>
      <main id="main" tabIndex={-1}>{children}</main>
      <Footer />
    </div>
  );
}

function Screen() {
  const { user, ready } = useAuth();
  const { location } = useRouter();
  const { route, params } = resolve(location.path);

  useEffect(() => {
    if (user || route?.public) document.title = `${route?.title ?? "Page introuvable"} — SmartLogistics`;
  }, [route, user]);

  if (!ready) {
    return (
      <main className="login-main" aria-label="Chargement">
        <div style={{ width: "min(420px, 90vw)" }}><SkeletonLines lines={4} /></div>
      </main>
    );
  }
  if (!user) {
    return route?.public ? <PublicShell>{route.render(params)}</PublicShell> : <LoginPage />;
  }
  return (
    <ReferenceProvider>
      <FiltersProvider>
        <Shell>{route ? route.render(params) : <NotFound />}</Shell>
      </FiltersProvider>
    </ReferenceProvider>
  );
}

export function App() {
  return (
    <ThemeProvider>
      <ToastProvider>
        <RouterProvider>
          <AuthProvider>
            <Screen />
          </AuthProvider>
        </RouterProvider>
      </ToastProvider>
    </ThemeProvider>
  );
}
