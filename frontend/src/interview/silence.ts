/**
 * SilencePlan executor (TDD §3.8, §6.2 step 2). Arms the pre-answer timers for one question:
 * think_time_s → rung 1; +nudge_gap_s after nudge 1 audio ends → rung 2; +nudge_gap_s → rung 3.
 * Timers pause while the typed box has focus (C8) and resume with the time that was left.
 * Uses the global setTimeout, so vitest fake timers drive it in tests.
 */
import type { SilencePlan } from "../api/types";

export type Rung = 1 | 2 | 3;

export class SilenceTimers {
  private timer: ReturnType<typeof setTimeout> | null = null;
  private dueAt = 0;
  private leftMs = 0;
  private nextRung: Rung | null = 1;
  private paused = false;

  constructor(
    private readonly plan: SilencePlan,
    private readonly onRung: (rung: Rung) => void,
    private readonly now: () => number = () => Date.now(),
  ) {}

  /** Question audio ended: wait think_time_s for the first speech. */
  armAfterQuestion(): void {
    this.nextRung = 1;
    this.schedule(this.plan.think_time_s * 1000);
  }

  /** A nudge finished playing: wait nudge_gap_s for the next rung. */
  armAfterNudge(): void {
    if (this.nextRung !== null) this.schedule(this.plan.nudge_gap_s * 1000);
  }

  /** Any speech (thinking out loud counts) cancels the pre-answer ladder. */
  cancel(): void {
    this.clear();
    this.leftMs = 0;
    this.paused = false;
  }

  pause(): void {
    if (this.timer === null || this.paused) return;
    this.leftMs = Math.max(0, this.dueAt - this.now());
    this.clear();
    this.paused = true;
  }

  resume(): void {
    if (!this.paused) return;
    this.paused = false;
    this.schedule(this.leftMs);
  }

  get pending(): boolean {
    return this.timer !== null || this.paused;
  }

  private schedule(ms: number): void {
    this.clear();
    this.dueAt = this.now() + ms;
    this.timer = setTimeout(() => this.fire(), ms);
  }

  private fire(): void {
    this.timer = null;
    const rung = this.nextRung;
    if (rung === null) return;
    this.nextRung = rung === 3 ? null : ((rung + 1) as Rung); // null: ladder finished
    this.onRung(rung);
  }

  private clear(): void {
    if (this.timer !== null) clearTimeout(this.timer);
    this.timer = null;
  }
}
