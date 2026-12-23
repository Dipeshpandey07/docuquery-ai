import { z } from "zod";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

const CitationSchema = z.object({
  number: z.number(),
  source: z.string(),
  page: z.number(),
  excerpt: z.string(),
});
export type Citation = z.infer<typeof CitationSchema>;

const DocumentsSchema = z.object({ sources: z.array(z.string()), chunks: z.number() });

export const EventSchema = z.discriminatedUnion("type", [
  z.object({ type: z.literal("citations"), citations: z.array(CitationSchema) }),
  z.object({ type: z.literal("text"), text: z.string() }),
  z.object({ type: z.literal("done") }),
  z.object({ type: z.literal("error"), message: z.string() }),
]);
export type AnswerEvent = z.infer<typeof EventSchema>;

async function request(path: string, sessionId: string, init: RequestInit) {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      ...init,
      headers: { ...init.headers, "X-Session-Id": sessionId },
    });
  } catch {
    throw new Error("Could not reach the server. Check that the backend is running.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(typeof body?.detail === "string" ? body.detail : `Request failed (HTTP ${response.status}).`);
  }
  return response;
}

export async function uploadDocument(file: File, sessionId: string) {
  const form = new FormData();
  form.append("file", file);
  const response = await request("/documents", sessionId, { method: "POST", body: form });
  return DocumentsSchema.parse(await response.json()).sources;
}

export async function clearDocuments(sessionId: string) {
  await request("/documents", sessionId, { method: "DELETE" });
}

/** Reads the streamed answer one JSON line at a time and checks each one. */
export async function* askQuestion(question: string, sessionId: string): AsyncGenerator<AnswerEvent> {
  const response = await request("/ask", sessionId, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question }),
  });
  if (!response.body) throw new Error("The server sent an empty answer.");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      if (line.trim()) yield EventSchema.parse(JSON.parse(line));
    }
    if (done) return;
  }
}
