/**
 * Dev-only control to view every page state with mock data. The state lives in `?state=`,
 * so each one has a shareable URL. Hidden in production builds.
 */
import { navigate, useLocation } from "../lib/router";

export function useDevState<S extends string>(
  states: readonly S[],
  fallback: S,
): S {
  const { search } = useLocation();
  const s = search.get("state");
  return import.meta.env.DEV && states.includes(s as S) ? (s as S) : fallback;
}

export function DevStateSwitcher({ states }: { states: readonly string[] }) {
  const { path, search } = useLocation();
  if (!import.meta.env.DEV) return null;
  const current = search.get("state") ?? states[0];
  return (
    <aside className="no-print fixed bottom-4 right-4 z-50 rounded-[6px] border border-line bg-surface p-3 text-xs shadow-lg">
      <label className="flex items-center gap-2">
        <span className="font-medium text-muted">Dev state</span>
        <select
          className="rounded border border-line px-2 py-1"
          value={current}
          onChange={(e) => navigate(`${path}?state=${e.target.value}`, true)}
        >
          {states.map((s) => (
            <option key={s} value={s}>
              {s}
            </option>
          ))}
        </select>
      </label>
    </aside>
  );
}
