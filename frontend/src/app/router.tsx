// Minimal History API router (the app has a dozen routes; no dependency needed).
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type MouseEvent, type ReactNode } from "react";

interface Location {
  path: string;
  search: URLSearchParams;
}

interface RouterValue {
  location: Location;
  navigate: (to: string, options?: { replace?: boolean }) => void;
}

const RouterContext = createContext<RouterValue | null>(null);

function read(): Location {
  return { path: window.location.pathname, search: new URLSearchParams(window.location.search) };
}

export function RouterProvider({ children }: { children: ReactNode }) {
  const [location, setLocation] = useState<Location>(read);

  useEffect(() => {
    const onPop = () => setLocation(read());
    window.addEventListener("popstate", onPop);
    return () => window.removeEventListener("popstate", onPop);
  }, []);

  const navigate = useCallback((to: string, options?: { replace?: boolean }) => {
    const current = window.location.pathname + window.location.search;
    if (to === current) return;
    if (options?.replace) window.history.replaceState(null, "", to);
    else window.history.pushState(null, "", to);
    const next = read();
    setLocation(next);
    if (!options?.replace) {
      window.scrollTo(0, 0);
      // Move focus to the new page title so screen readers announce the page change.
      window.requestAnimationFrame(() => document.getElementById("page-title")?.focus());
    }
  }, []);

  const value = useMemo(() => ({ location, navigate }), [location, navigate]);
  return <RouterContext.Provider value={value}>{children}</RouterContext.Provider>;
}

export function useRouter(): RouterValue {
  const value = useContext(RouterContext);
  if (!value) throw new Error("useRouter outside RouterProvider");
  return value;
}

export function matchPath(pattern: string, path: string): Record<string, string> | null {
  const parts = pattern.split("/").filter(Boolean);
  const actual = path.split("/").filter(Boolean);
  if (parts.length !== actual.length) return null;
  const params: Record<string, string> = {};
  for (let i = 0; i < parts.length; i += 1) {
    const expected = parts[i] ?? "";
    const value = actual[i] ?? "";
    if (expected.startsWith(":")) params[expected.slice(1)] = decodeURIComponent(value);
    else if (expected !== value) return null;
  }
  return params;
}

/** Read and write one query-string parameter (history.replaceState: no new history entry). */
export function useSearchParam(name: string): [string | null, (value: string | null) => void] {
  const { location, navigate } = useRouter();
  const value = location.search.get(name);
  const set = useCallback(
    (next: string | null) => {
      const params = new URLSearchParams(window.location.search);
      if (next === null || next === "") params.delete(name);
      else params.set(name, next);
      const text = params.toString();
      navigate(`${window.location.pathname}${text ? `?${text}` : ""}`, { replace: true });
    },
    [name, navigate],
  );
  return [value, set];
}

interface LinkProps {
  to: string;
  children: ReactNode;
  className?: string;
  ariaCurrent?: boolean;
  title?: string;
}

export function Link({ to, children, className, ariaCurrent, title }: LinkProps) {
  const { navigate } = useRouter();
  const onClick = (event: MouseEvent<HTMLAnchorElement>) => {
    if (event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    navigate(to);
  };
  return (
    <a href={to} className={className} onClick={onClick} aria-current={ariaCurrent ? "page" : undefined} title={title}>
      {children}
    </a>
  );
}
