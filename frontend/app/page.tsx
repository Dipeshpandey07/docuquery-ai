"use client";

import { type ChangeEvent, type FormEvent, useRef, useState } from "react";
import { askQuestion, type Citation, clearDocuments, uploadDocument } from "../lib/api";

type Turn = { question: string; answer: string; citations: Citation[] };

const messageOf = (error: unknown) => (error instanceof Error ? error.message : "Something went wrong.");

export default function Home() {
  const session = useRef("");
  const [sources, setSources] = useState<string[]>([]);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");

  const sessionId = () => (session.current ||= crypto.randomUUID());

  async function run(label: string, action: () => Promise<void>) {
    setBusy(label);
    setError("");
    try {
      await action();
    } catch (reason) {
      setError(messageOf(reason));
    } finally {
      setBusy("");
    }
  }

  function upload(event: ChangeEvent<HTMLInputElement>) {
    const files = [...(event.target.files ?? [])];
    event.target.value = "";
    void run("Reading documents", async () => {
      for (const file of files) setSources(await uploadDocument(file, sessionId()));
    });
  }

  function clear() {
    void run("Clearing", async () => {
      await clearDocuments(sessionId());
      setSources([]);
      setTurns([]);
    });
  }

  function ask(event: FormEvent) {
    event.preventDefault();
    const text = question.trim();
    if (text.length < 3) return;
    void run("Finding the answer", async () => {
      setQuestion("");
      setTurns((all) => [...all, { question: text, answer: "", citations: [] }]);
      const updateLast = (change: (turn: Turn) => Turn) =>
        setTurns((all) => all.map((turn, index) => (index === all.length - 1 ? change(turn) : turn)));

      for await (const item of askQuestion(text, sessionId())) {
        if (item.type === "error") throw new Error(item.message);
        if (item.type === "citations") updateLast((turn) => ({ ...turn, citations: item.citations }));
        if (item.type === "text") updateLast((turn) => ({ ...turn, answer: turn.answer + item.text }));
      }
    });
  }

  return (
    <main>
      <h1>DocuQuery AI</h1>
      <p>Upload documents, ask a question, and check the page behind each answer.</p>

      <section>
        <label className="button">
          Upload PDF, TXT or MD
          <input type="file" accept=".pdf,.txt,.md" multiple disabled={!!busy} onChange={upload} />
        </label>
        {sources.length > 0 && (
          <>
            <ul>{sources.map((source) => <li key={source}>{source}</li>)}</ul>
            <button type="button" className="quiet" disabled={!!busy} onClick={clear}>Clear documents</button>
          </>
        )}
      </section>

      {turns.map((turn, index) => (
        <article key={index}>
          <h2>{turn.question}</h2>
          <p className="answer">{turn.answer}</p>
          {turn.citations.length > 0 && (
            <details>
              <summary>Sources</summary>
              <ol>
                {turn.citations.map((item) => (
                  <li key={item.number}><strong>{item.source}, page {item.page}</strong><br />{item.excerpt}</li>
                ))}
              </ol>
            </details>
          )}
        </article>
      ))}

      <p role="status">{busy && `${busy}...`}</p>
      {error && <p role="alert">{error}</p>}

      <form onSubmit={ask}>
        <input
          aria-label="Question"
          placeholder={sources.length ? "Ask about your documents" : "Upload a document first"}
          value={question}
          maxLength={1000}
          disabled={!sources.length || !!busy}
          onChange={(event) => setQuestion(event.target.value)}
        />
        <button disabled={!sources.length || !!busy || question.trim().length < 3}>Ask</button>
      </form>
    </main>
  );
}
