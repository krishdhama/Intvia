import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { SilencePlan, Turn } from "../api/types";
import { isUnfinished, pauseAction } from "./eot";
import {
  initialRoom,
  needsTypedBox,
  roomReducer,
  type RoomEvent,
  type RoomState,
} from "./machine";
import { SilenceTimers } from "./silence";
import { KeystrokeTimeline, speechTimeline } from "./timeline";

const PLAN: SilencePlan = {
  think_time_s: 12,
  nudge1_text: "Take your time; thinking out loud is fine.",
  nudge2_text: "In simple terms, what is a cache?",
  move_on_text: "No problem, let's look at something else.",
  nudge_gap_s: 12,
  midanswer_backchannel_s: 5,
  end_of_turn_pause_s: 2.5,
  eot_check_s: 1.5,
  max_answer_s: 180,
};
const turn = (kind: Turn["kind"], done = false): Turn => ({
  text: "q",
  audio_mp3_b64: null,
  kind,
  silence_plan: kind === "question" ? PLAN : null,
  remaining_s: 1700,
  done,
});
const run = (
  events: RoomEvent[],
  start: RoomState = initialRoom(true),
): RoomState => events.reduce(roomReducer, start);

describe("room reducer", () => {
  it("runs question → listen → answer → wait → next question", () => {
    const s = run([
      { type: "TURN", turn: turn("question") },
      { type: "PLAYBACK_ENDED" },
    ]);
    expect(s.status).toBe("listening_pre");
    const answered = run(
      [{ type: "SPEECH_START" }, { type: "ANSWER_SENT" }],
      s,
    );
    expect(answered.status).toBe("waiting");
    expect(
      roomReducer(answered, { type: "TURN", turn: turn("follow_up") }).status,
    ).toBe("speaking");
  });

  it("climbs the silence ladder and waits after rung 3", () => {
    let s = run([
      { type: "TURN", turn: turn("question") },
      { type: "PLAYBACK_ENDED" },
    ]);
    s = run(
      [
        { type: "SILENCE_SENT", rung: 1 },
        { type: "TURN", turn: turn("nudge") },
      ],
      s,
    );
    expect([s.status, s.silenceRung]).toEqual(["speaking", 1]); // a nudge keeps the rung
    s = run([{ type: "PLAYBACK_ENDED" }, { type: "SILENCE_SENT", rung: 2 }], s);
    s = run(
      [
        { type: "TURN", turn: turn("nudge") },
        { type: "PLAYBACK_ENDED" },
        { type: "SILENCE_SENT", rung: 3 },
      ],
      s,
    );
    expect([s.status, s.silenceRung]).toEqual(["waiting", 3]);
    expect(
      roomReducer(s, { type: "TURN", turn: turn("bridge") }).silenceRung,
    ).toBe(0);
  });

  it("barge-in during playback starts the answer", () => {
    const s = run([
      { type: "TURN", turn: turn("question") },
      { type: "SPEECH_START" },
    ]);
    expect(s.status).toBe("answering");
  });

  it("a backchannel turn returns to the answer", () => {
    const s = run([
      { type: "TURN", turn: turn("question") },
      { type: "PLAYBACK_ENDED" },
      { type: "SPEECH_START" },
      { type: "TURN", turn: turn("backchannel") },
      { type: "PLAYBACK_ENDED" },
    ]);
    expect(s.status).toBe("answering");
  });

  it("typing: open, close, submit; mic loss opens the box (C8)", () => {
    const listening = run([
      { type: "TURN", turn: turn("question") },
      { type: "PLAYBACK_ENDED" },
    ]);
    const typing = roomReducer(listening, { type: "TYPE_OPEN" });
    expect(typing.status).toBe("typing");
    expect(roomReducer(typing, { type: "TYPE_CLOSE" }).status).toBe(
      "listening_pre",
    );
    expect(roomReducer(typing, { type: "TYPED_SUBMIT" }).status).toBe(
      "waiting",
    );
    expect(roomReducer(listening, { type: "MIC_LOST" }).status).toBe("typing");
    expect(roomReducer(initialRoom(true), { type: "TYPE_OPEN" }).status).toBe(
      "idle",
    ); // not while idle
  });

  it("reconnecting returns to where it was; closing ends in done; expired is final", () => {
    const listening = run([
      { type: "TURN", turn: turn("question") },
      { type: "PLAYBACK_ENDED" },
    ]);
    const lost = roomReducer(listening, { type: "NETWORK_ERROR" });
    expect(roomReducer(lost, { type: "NETWORK_ERROR" })).toBe(lost);
    expect(roomReducer(lost, { type: "NETWORK_OK" }).status).toBe(
      "listening_pre",
    );
    const closing = roomReducer(listening, {
      type: "TURN",
      turn: turn("closing", true),
    });
    expect(roomReducer(closing, { type: "PLAYBACK_ENDED" }).status).toBe(
      "done",
    );
    const expired = roomReducer(listening, { type: "EXPIRED" });
    expect(roomReducer(expired, { type: "TURN", turn: turn("question") })).toBe(
      expired,
    );
  });

  it("ignores events that do not apply", () => {
    const idle = initialRoom(false);
    for (const e of [
      { type: "PLAYBACK_ENDED" },
      { type: "SPEECH_START" },
      { type: "ANSWER_SENT" },
      { type: "SILENCE_SENT", rung: 1 },
      { type: "TYPE_CLOSE" },
      { type: "MIC_LOST" },
      { type: "MIC_BACK" },
      { type: "NETWORK_OK" },
    ] as RoomEvent[]) {
      expect(roomReducer(idle, e)).toEqual(idle);
    }
  });

  it("STT fallback without on-device speech needs the typed box", () => {
    const s = roomReducer(initialRoom(false), {
      type: "TURN",
      turn: turn("question"),
      sttFallback: true,
    });
    expect(needsTypedBox(s)).toBe(true);
    expect(
      needsTypedBox(
        roomReducer(initialRoom(true), {
          type: "TURN",
          turn: turn("question"),
          sttFallback: true,
        }),
      ),
    ).toBe(false);
  });
});

describe("end-of-turn check", () => {
  it.each([
    ["and so", true, true],
    ["I used Redis because", true, true],
    ["I used Redis.", true, false],
    ["I used Redis", false, true], // not final yet
  ])("'%s' final=%s → unfinished=%s", (text, final, unfinished) => {
    expect(isUnfinished({ text, final })).toBe(unfinished);
  });

  it("without on-device speech a 2.5 s pause ends the answer", () => {
    expect(pauseAction(2.4, PLAN, null, false, false)).toBe("wait");
    expect(pauseAction(2.5, PLAN, null, false, false)).toBe("end");
  });

  it("finished sentence ends at 2.5 s; unfinished waits, backchannels at 5 s, ends 5 s later", () => {
    const done = { text: "That's it.", final: true };
    const open = { text: "I cached it because", final: true };
    expect(pauseAction(1.0, PLAN, done, true, false)).toBe("wait");
    expect(pauseAction(2.0, PLAN, done, true, false)).toBe("wait");
    expect(pauseAction(2.5, PLAN, done, true, false)).toBe("end");
    expect(pauseAction(3.0, PLAN, open, true, false)).toBe("wait");
    expect(pauseAction(5.0, PLAN, open, true, false)).toBe("backchannel");
    expect(pauseAction(9.0, PLAN, open, true, true)).toBe("wait");
    expect(pauseAction(10.0, PLAN, open, true, true)).toBe("end");
    expect(isUnfinished(null)).toBe(false);
  });
});

describe("silence timers", () => {
  beforeEach(() => vi.useFakeTimers());
  afterEach(() => vi.useRealTimers());

  it("fires rung 1 at think time, then rungs 2 and 3 a gap after each nudge", () => {
    const rungs: number[] = [];
    const t = new SilenceTimers(
      PLAN,
      (r) => rungs.push(r),
      () => Date.now(),
    );
    t.armAfterQuestion();
    vi.advanceTimersByTime(11_999);
    expect(rungs).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(rungs).toEqual([1]);
    vi.advanceTimersByTime(30_000); // no timer until the nudge audio has played
    t.armAfterNudge();
    vi.advanceTimersByTime(12_000);
    t.armAfterNudge();
    vi.advanceTimersByTime(12_000);
    expect(rungs).toEqual([1, 2, 3]);
    t.armAfterNudge(); // ladder finished
    vi.advanceTimersByTime(60_000);
    expect(rungs).toEqual([1, 2, 3]);
    expect(t.pending).toBe(false);
  });

  it("speech cancels; typing focus pauses and resumes with the time left", () => {
    const rungs: number[] = [];
    const t = new SilenceTimers(
      PLAN,
      (r) => rungs.push(r),
      () => Date.now(),
    );
    t.armAfterQuestion();
    vi.advanceTimersByTime(5_000);
    t.pause();
    t.pause(); // idempotent
    vi.advanceTimersByTime(60_000);
    expect(rungs).toEqual([]);
    expect(t.pending).toBe(true);
    t.resume();
    t.resume();
    vi.advanceTimersByTime(6_999);
    expect(rungs).toEqual([]);
    vi.advanceTimersByTime(1);
    expect(rungs).toEqual([1]);
    t.armAfterNudge();
    t.cancel();
    vi.advanceTimersByTime(60_000);
    expect(rungs).toEqual([1]);
    t.pause(); // nothing to pause
    expect(t.pending).toBe(false);
  });
});

describe("timelines", () => {
  it("builds pauses from VAD segments in order", () => {
    const tl = speechTimeline(10, [
      { start_ts: 20, end_ts: 25 },
      { start_ts: 13, end_ts: 18 },
    ]);
    expect(tl).toEqual({
      question_end_ts: 10,
      first_speech_ts: 13,
      segments: [
        { start_ts: 13, end_ts: 18 },
        { start_ts: 20, end_ts: 25 },
      ],
      pauses: [2],
    });
    expect(speechTimeline(5, []).first_speech_ts).toBeNull();
  });

  it("typed answers: first keystroke is first speech, no segments (C8)", () => {
    let now = 100;
    const k = new KeystrokeTimeline(95, () => now);
    expect(k.build().first_speech_ts).toBeNull();
    k.keystroke();
    now = 140;
    k.keystroke();
    expect(k.build()).toEqual({
      question_end_ts: 95,
      first_speech_ts: 100,
      segments: [],
      pauses: [],
    });
  });
});
