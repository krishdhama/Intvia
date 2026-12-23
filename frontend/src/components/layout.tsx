/** Page chrome from the design PNG: logo, top bar, footer, page shell, setup stepper. */
import { useState, type ReactNode } from "react";
import { Link } from "../lib/router";
import { ClockIcon } from "./icons";

export function Logo({ size = "md" }: { size?: "md" | "lg" }) {
  const bars = [6, 12, 18, 10, 14];
  const h = size === "lg" ? 28 : 20;
  return (
    <Link
      href="/"
      className="inline-flex items-center gap-2 text-brand no-underline"
      aria-label="Intvia home"
    >
      <svg width={h} height={h} viewBox="0 0 24 24" aria-hidden="true">
        {bars.map((b, i) => (
          <rect
            key={i}
            x={2 + i * 4.4}
            y={12 - b / 2}
            width="2.4"
            height={b}
            rx="1.2"
            fill="currentColor"
          />
        ))}
      </svg>
      <span
        className={`wordmark font-semibold ${size === "lg" ? "text-3xl" : "text-xl"}`}
      >
        Intvia
      </span>
    </Link>
  );
}

export function TopBar({ remainingS }: { remainingS?: number }) {
  const [open, setOpen] = useState(false);
  return (
    <header className="mast">
      <div className="mast-inner">
        <Logo />
        {remainingS !== undefined ? (
          <Countdown remainingS={remainingS} />
        ) : (
          <>
            <nav
              aria-label="Main"
              className={open ? "mast-links is-open" : "mast-links"}
              id="mast-links"
            >
              <a href="/#features" onClick={() => setOpen(false)}>
                Features
              </a>
              <a href="/#how" onClick={() => setOpen(false)}>
                How it works
              </a>
              <a href="/#faq" onClick={() => setOpen(false)}>
                FAQ
              </a>
            </nav>
            <Link href="/setup" className="action nav-action">
              Start interview ↗
            </Link>
            <button
              type="button"
              className="menu-toggle"
              aria-expanded={open}
              aria-controls="mast-links"
              onClick={() => setOpen(!open)}
            >
              {open ? "Close" : "Menu"}
            </button>
          </>
        )}
      </div>
    </header>
  );
}

export function Countdown({ remainingS }: { remainingS: number }) {
  const s = Math.max(0, Math.round(remainingS));
  const text = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  return (
    <p className="flex items-center gap-2 text-sm text-ink" aria-live="off">
      <ClockIcon />
      <span>
        <span className="tabular-nums">{text}</span> remaining
      </span>
    </p>
  );
}

export function Footer() {
  return (
    <footer className="site-footer">
      <Logo />
      <nav aria-label="Footer">
        <Link href="/about">About</Link>
        <Link href="/privacy">Privacy</Link>
        <a href="https://github.com/krishdhama/Intvia">GitHub ↗</a>
      </nav>
    </footer>
  );
}

export function Page({
  children,
  focus,
  wide,
  remainingS,
}: {
  children: ReactNode;
  focus?: boolean;
  wide?: boolean;
  remainingS?: number;
}) {
  return (
    <div className="flex min-h-screen flex-col">
      <a className="skip" href="#main-content">
        Skip to content
      </a>
      <TopBar remainingS={focus ? (remainingS ?? 1800) : undefined} />
      <main
        id="main-content"
        className={
          wide
            ? "w-full flex-1"
            : "app-main mx-auto w-full max-w-6xl flex-1 px-6 py-10"
        }
      >
        {children}
      </main>
      {!focus && <Footer />}
    </div>
  );
}

export function Heading({ title, sub }: { title: string; sub?: string }) {
  return (
    <div className="mb-6">
      <h1 className="font-serif text-3xl font-semibold text-brand">{title}</h1>
      {sub && <p className="mt-2 text-muted">{sub}</p>}
    </div>
  );
}

const STEPS = ["Setup", "Interview", "Report"] as const;

export function Stepper({ current }: { current: (typeof STEPS)[number] }) {
  return (
    <ol aria-label="Progress" className="space-y-6 text-sm">
      {STEPS.map((step, i) => {
        const active = step === current;
        return (
          <li
            key={step}
            className="flex items-center gap-3"
            aria-current={active ? "step" : undefined}
          >
            <span
              className={`grid h-6 w-6 place-items-center rounded-full border text-xs ${
                active
                  ? "border-primary bg-primary text-surface"
                  : "border-line text-muted"
              }`}
            >
              {i + 1}
            </span>
            <span
              className={active ? "font-medium text-primary" : "text-muted"}
            >
              {step}
            </span>
          </li>
        );
      })}
    </ol>
  );
}
