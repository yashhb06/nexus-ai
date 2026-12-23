import type { ChatEvent } from "@/types/api";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

const OFFLINE = "Can't reach NEXUS AI. Check your connection and try again.";

async function request(path: string, init: RequestInit = {}): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      ...init,
      headers: init.body ? { "Content-Type": "application/json" } : undefined,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(OFFLINE, 0);
  }
  if (response.ok) return response;

  const body = await response.json().catch(() => null);
  if (response.status === 401 && path !== "/auth/login" && location.pathname !== "/login") {
    // A full page load also clears everything held in memory for the previous session.
    // eslint-disable-next-line @next/next/no-location-assign-relative-destination
    location.assign("/login?expired=1");
  }
  throw new ApiError(body?.error?.message ?? OFFLINE, response.status);
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await request(path, {
    method,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return response.status === 204 ? (undefined as T) : response.json();
}

/** Send a chat message and report server-sent progress events as they arrive. */
export async function streamChat(
  body: { message: string; conversation_id: string | null; channel: "text" | "voice" },
  onEvent: (event: ChatEvent) => void,
  signal: AbortSignal,
): Promise<void> {
  const response = await request("/chat/stream", {
    method: "POST",
    body: JSON.stringify(body),
    signal,
  });
  if (!response.body) throw new ApiError(OFFLINE, 0);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = "";
  let finished = false;
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += value;
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";
    for (const frame of frames) {
      if (!frame.startsWith("data: ")) continue;
      const event = JSON.parse(frame.slice(6)) as ChatEvent;
      finished ||= event.type === "message" || event.type === "error";
      onEvent(event);
    }
  }
  if (!finished) throw new ApiError("The connection closed before the answer arrived.", 0);
}
