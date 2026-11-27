import type { ChatResponse, StreamEvent } from "./types";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

/**
 * Send a message and read the server-sent events as they arrive.
 * `onStep` fires once per agent so the UI can show what is happening.
 */
export async function sendMessage(
  message: string,
  sessionId: string | null,
  onStep: (label: string) => void,
): Promise<ChatResponse> {
  const response = await fetch(`${API_URL}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  if (!response.ok || !response.body) {
    throw new Error(`Request failed with status ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let final: ChatResponse | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // Events are separated by a blank line.
    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const raw = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      const dataLine = raw.split("\n").find((line) => line.startsWith("data: "));
      if (dataLine) {
        const event = JSON.parse(dataLine.slice(6)) as StreamEvent;
        if (event.type === "step") onStep(event.label);
        else final = event.data;
      }
      boundary = buffer.indexOf("\n\n");
    }
  }

  if (!final) throw new Error("The stream ended without a reply");
  return final;
}
