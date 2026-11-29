/** Page chrome from the design PNG: logo, top bar, footer, page shell, setup stepper. */
import type { ReactNode } from "react";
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
        className={`font-serif font-semibold ${size === "lg" ? "text-3xl" : "text-xl"}`}
      >
        Intvia
      </span>
    </Link>
  );
}

export function TopBar({ remainingS }: { remainingS?: number }) {
  return (
    <header className="border-b border-line bg-surface">
      <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-6">
        <Logo />
        {remainingS === undefined ? (
          <nav aria-label="Main" className="flex gap-8 text-sm">
            <Link href="/about" className="text-ink hover:text-primary">
              How it works
            </Link>
            <Link href="/privacy" className="text-ink hover:text-primary">
              Privacy
            </Link>
          </nav>
        ) : (
          <Countdown remainingS={remainingS} />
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
    <footer className="mx-auto flex max-w-6xl items-center justify-between border-t border-line px-6 py-4 text-sm text-muted">
      <p>Free practice. Your data is deleted within 24 hours.</p>
      <nav aria-label="Footer" className="flex gap-6">
        <Link href="/about">How it works</Link>
        <Link href="/privacy">Privacy</Link>
      </nav>
    </footer>
  );
}

export function Page({
  children,
  focus,
  remainingS,
}: {
  children: ReactNode;
  focus?: boolean;
  remainingS?: number;
}) {
  return (
    <div className="flex min-h-screen flex-col">
      <TopBar remainingS={focus ? (remainingS ?? 1800) : undefined} />
      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-10">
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
