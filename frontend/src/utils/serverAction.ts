import { useCallback, useEffect, useRef, useState } from "react";

/**
 * What a page callback may return. A Promise lets the page show a confirmed
 * state only after the server answered; a plain `void` callback means the page
 * cannot know the outcome, so it never claims success (UI-A08, UI-S39).
 */
export type ServerActionResult = void | Promise<unknown>;

export type ServerActionPhase = "pending" | "confirmed" | "failed";

export interface ServerActionNote {
  readonly phase: ServerActionPhase;
  readonly text: string;
}

export interface ServerActionMessages {
  /** Shown while waiting; must not read as success. */
  readonly pending: string;
  /** Shown only after the callback's Promise resolved. */
  readonly confirmed: string;
}

export const SERVER_ACTION_FAILED =
  "Sunucu isteği reddetti veya yanıt vermedi; değişiklik yapıldığı varsayılmadı.";

function isPromiseLike(value: unknown): value is PromiseLike<unknown> {
  return typeof value === "object" && value !== null && typeof (value as PromiseLike<unknown>).then === "function";
}

/** Track one server-bound action; stale results (newer action or unmount) are discarded. */
export function useServerAction(): {
  readonly note: ServerActionNote | null;
  readonly inFlight: boolean;
  readonly run: (action: () => ServerActionResult, messages: ServerActionMessages) => void;
  readonly setLocalNote: (note: ServerActionNote | null) => void;
} {
  const [note, setNote] = useState<ServerActionNote | null>(null);
  const [inFlight, setInFlight] = useState(false);
  const seq = useRef(0);

  useEffect(() => {
    const current = seq;
    return () => {
      current.current += 1;
    };
  }, []);

  const run = useCallback((action: () => ServerActionResult, messages: ServerActionMessages) => {
    seq.current += 1;
    const id = seq.current;
    setNote({ phase: "pending", text: messages.pending });
    let result: ServerActionResult;
    try {
      result = action();
    } catch {
      setNote({ phase: "failed", text: SERVER_ACTION_FAILED });
      return;
    }
    if (!isPromiseLike(result)) {
      return;
    }
    setInFlight(true);
    result.then(
      () => {
        if (id === seq.current) {
          setInFlight(false);
          setNote({ phase: "confirmed", text: messages.confirmed });
        }
      },
      () => {
        if (id === seq.current) {
          setInFlight(false);
          setNote({ phase: "failed", text: SERVER_ACTION_FAILED });
        }
      },
    );
  }, []);

  const setLocalNote = useCallback((next: ServerActionNote | null) => {
    seq.current += 1;
    setInFlight(false);
    setNote(next);
  }, []);

  return { note, inFlight, run, setLocalNote };
}
