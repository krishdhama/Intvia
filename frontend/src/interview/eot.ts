/**
 * End-of-turn heuristic (TDD §6.2 step 4, v1.1 C4). Pure: given the pause so far and the
 * on-device partial transcript (if any), decide what the room does next.
 *
 * - Without on-device speech: pause timing only; a 2.5 s pause ends the answer.
 * - With it: at 1.5 s, an unfinished sentence (ends with an `unfinished_endings` word, or the
 *   partial is not final) keeps listening and arms the 5 s backchannel; a finished one ends
 *   at 2.5 s. After the backchannel, a further 5 s of silence ends the answer.
 */
import type { SilencePlan } from "../api/types";

export const UNFINISHED_ENDINGS = [
  "and",
  "so",
  "because",
  "like",
  "um",
  "uh",
  "but",
  "or",
];

export type PauseAction = "wait" | "backchannel" | "end";

export interface Partial {
  text: string;
  final: boolean;
}

export function isUnfinished(
  partial: Partial | null,
  endings = UNFINISHED_ENDINGS,
): boolean {
  if (partial === null) return false;
  const words = partial.text.toLowerCase().match(/[a-z']+/g) ?? [];
  const last = words.at(-1);
  return !partial.final || (last !== undefined && endings.includes(last));
}

/**
 * @param pauseS seconds since speech ended
 * @param backchannelPlayed whether "Mm-hm, go on." already played in this pause
 */
export function pauseAction(
  pauseS: number,
  plan: SilencePlan,
  partial: Partial | null,
  onDeviceSpeech: boolean,
  backchannelPlayed: boolean,
): PauseAction {
  if (!onDeviceSpeech)
    return pauseS >= plan.end_of_turn_pause_s ? "end" : "wait";
  if (pauseS < plan.eot_check_s) return "wait";
  if (!isUnfinished(partial))
    return pauseS >= plan.end_of_turn_pause_s ? "end" : "wait";
  if (!backchannelPlayed)
    return pauseS >= plan.midanswer_backchannel_s ? "backchannel" : "wait";
  return pauseS >= 2 * plan.midanswer_backchannel_s ? "end" : "wait";
}
