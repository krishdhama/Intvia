/**
 * Answer timelines (TDD §6.2 steps 5 and 5a). Times are seconds on the client's monotonic
 * clock (performance.now() / 1000).
 */
import type { SpeechSegment, SpeechTimeline } from "../api/types";

/** From VAD segments: gaps between segments are the pauses. */
export function speechTimeline(
  questionEndTs: number,
  segments: SpeechSegment[],
): SpeechTimeline {
  const sorted = [...segments].sort((a, b) => a.start_ts - b.start_ts);
  const pauses = sorted
    .slice(1)
    .map((s, i) =>
      Math.max(0, s.start_ts - (sorted[i] as SpeechSegment).end_ts),
    );
  return {
    question_end_ts: questionEndTs,
    first_speech_ts: sorted[0]?.start_ts ?? null,
    segments: sorted,
    pauses,
  };
}

/** Typed answer (FR-51, C8): the first keystroke counts as first speech; no segments, so the
 * server uses the typed default for fluency. */
export class KeystrokeTimeline {
  private first: number | null = null;

  constructor(
    private readonly questionEndTs: number,
    private readonly now: () => number = () => performance.now() / 1000,
  ) {}

  keystroke(): void {
    if (this.first === null) this.first = this.now();
  }

  build(): SpeechTimeline {
    return {
      question_end_ts: this.questionEndTs,
      first_speech_ts: this.first,
      segments: [],
      pauses: [],
    };
  }
}
