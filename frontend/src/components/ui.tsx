/** Shared building blocks styled after the design PNG. */
import type { ButtonHTMLAttributes, ReactNode } from "react";

type Variant = "primary" | "secondary" | "danger" | "ghost";

const VARIANTS: Record<Variant, string> = {
  primary: "bg-primary text-surface hover:brightness-110 disabled:opacity-50",
  secondary:
    "border border-ink/70 bg-surface text-ink hover:bg-page disabled:opacity-50",
  danger: "bg-danger text-surface hover:brightness-110 disabled:opacity-50",
  ghost: "text-primary hover:underline disabled:opacity-50",
};

export function Button({
  variant = "primary",
  className = "",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant }) {
  return (
    <button
      type="button"
      className={`inline-flex items-center justify-center gap-2 rounded-[6px] px-5 py-2.5 text-sm font-medium disabled:cursor-not-allowed ${VARIANTS[variant]} ${className}`}
      {...rest}
    />
  );
}

export function Card({
  children,
  className = "",
  title,
}: {
  children: ReactNode;
  className?: string;
  title?: ReactNode;
}) {
  return (
    <section
      className={`rounded-[12px] border border-line bg-surface p-6 shadow-sm ${className}`}
    >
      {title && (
        <h2 className="mb-4 font-serif text-xl font-semibold text-brand">
          {title}
        </h2>
      )}
      {children}
    </section>
  );
}

type Tone = "info" | "warn" | "danger" | "success";
const TONES: Record<Tone, string> = {
  info: "border-primary/30 bg-primary-soft text-ink",
  warn: "border-warn/30 bg-warn-soft text-warn",
  danger: "border-danger/30 bg-danger-soft text-danger",
  success: "border-success/30 bg-success-soft text-success",
};

/** Banners for states (wake, quota, errors). role=status, or alert for errors. */
export function Notice({
  tone = "info",
  children,
}: {
  tone?: Tone;
  children: ReactNode;
}) {
  return (
    <div
      role={tone === "danger" ? "alert" : "status"}
      className={`rounded-[6px] border px-4 py-3 text-sm ${TONES[tone]}`}
    >
      {children}
    </div>
  );
}

export function Pill({
  children,
  tone = "success",
}: {
  children: ReactNode;
  tone?: Tone;
}) {
  return (
    <span
      className={`inline-flex items-center gap-2 rounded-full px-4 py-2 text-sm ${TONES[tone]}`}
    >
      {children}
    </span>
  );
}

/** Score row from the report card: label, bar, number. */
export function ScoreBar({
  label,
  value,
  max,
}: {
  label: string;
  value: number;
  max: number;
}) {
  const pct = Math.round((100 * value) / max);
  return (
    <div className="grid grid-cols-[1fr_8rem_2.5rem] items-center gap-3 py-1.5 text-sm">
      <span>{label}</span>
      <span
        className="h-2 rounded-full bg-line"
        role="meter"
        aria-valuenow={value}
        aria-valuemin={0}
        aria-valuemax={max}
        aria-label={label}
      >
        <span
          className="block h-2 rounded-full bg-[#5fae6e]"
          style={{ width: `${pct}%` }}
        />
      </span>
      <span className="text-right tabular-nums">
        {Number.isInteger(value) ? value : value.toFixed(1)}
      </span>
    </div>
  );
}

/** Interviewer waveform: animated bars while speaking, flat otherwise. */
export function Waveform({ active }: { active: boolean }) {
  const bars = [
    4, 8, 14, 10, 22, 16, 28, 18, 12, 24, 30, 20, 14, 26, 18, 10, 16, 8, 4,
  ];
  return (
    <div
      className="flex h-12 items-center justify-center gap-1 text-primary"
      aria-hidden="true"
    >
      {bars.map((h, i) => (
        <span
          key={i}
          className={`w-1 rounded-full bg-current ${active ? "animate-pulse" : "opacity-60"}`}
          style={{
            height: active ? h : Math.max(4, h / 4),
            animationDelay: `${i * 60}ms`,
          }}
        />
      ))}
    </div>
  );
}

/** Round control from the interview room (Mic on / Camera off / End interview). */
export function RoundButton({
  icon,
  label,
  tone = "neutral",
  ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  icon: ReactNode;
  label: string;
  tone?: "neutral" | "success" | "danger";
}) {
  const ring = {
    neutral: "border-line text-ink",
    success: "border-success text-success bg-success-soft",
    danger: "border-danger text-danger bg-danger-soft",
  }[tone];
  return (
    <button
      type="button"
      className="flex flex-col items-center gap-1.5 text-xs text-ink"
      {...rest}
    >
      <span
        className={`grid h-11 w-11 place-items-center rounded-full border ${ring}`}
      >
        {icon}
      </span>
      {label}
    </button>
  );
}

export function Spinner({ label }: { label: string }) {
  return (
    <span role="status" className="inline-flex items-center gap-3 text-muted">
      <span
        className="h-5 w-5 animate-spin rounded-full border-2 border-line border-t-primary"
        aria-hidden="true"
      />
      {label}
    </span>
  );
}
