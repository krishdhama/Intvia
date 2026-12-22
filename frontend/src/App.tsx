/** Routes from SITEMAP.md §2. */
import type { ReactElement } from "react";
import { match, useLocation } from "./lib/router";
import Check from "./pages/Check";
import Consent from "./pages/Consent";
import Gallery from "./pages/Gallery";
import Interview from "./pages/Interview";
import Landing from "./pages/Landing";
import Preparing from "./pages/Preparing";
import ReportPage from "./pages/Report";
import Setup from "./pages/Setup";
import { About, NotFound, Privacy } from "./pages/Static";

type Route = [
  pattern: string,
  render: (p: Record<string, string>) => ReactElement,
];

export const ROUTES: Route[] = [
  ["/", () => <Landing />],
  ["/setup", () => <Setup />],
  ["/consent", () => <Consent />],
  ["/check", () => <Check />],
  ["/preparing/:id", (p) => <Preparing id={p.id ?? ""} />],
  ["/interview/:id", (p) => <Interview id={p.id ?? ""} />],
  ["/report/:id", (p) => <ReportPage key={p.id} id={p.id ?? ""} />],
  ["/privacy", () => <Privacy />],
  ["/about", () => <About />],
  ["/dev/gallery", () => <Gallery />],
];

export function resolve(path: string): ReactElement {
  for (const [pattern, render] of ROUTES) {
    const params = match(pattern, path);
    if (params) return render(params);
  }
  return <NotFound />;
}

export default function App() {
  const { path } = useLocation();
  return resolve(path);
}
