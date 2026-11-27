"use client";

import { FormEvent, useEffect, useRef, useState } from "react";

import ProfilePanel from "@/components/ProfilePanel";
import { sendMessage } from "@/lib/api";
import type { ChatResponse } from "@/lib/types";

interface Message {
  role: "user" | "assistant";
  content: string;
}

const SUGGESTIONS = [
  "I want to do a master's in computer science in the UK",
  "Are there tuition fees in Germany?",
  "Which scholarships can I apply for?",
  "How long can I work after graduating in Canada?",
];

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([
    {
      role: "assistant",
      content:
        "Hi! I can answer questions about studying in the UK, USA, Canada, Australia and Germany, and connect you with a counselor. Where would you like to study?",
    },
  ]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [step, setStep] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [last, setLast] = useState<ChatResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, step]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setMessages((m) => [...m, { role: "user", content: message }]);
    setInput("");
    setBusy(true);
    setError(null);
    try {
      const result = await sendMessage(message, sessionId, setStep);
      setSessionId(result.session_id);
      setLast(result);
      setMessages((m) => [...m, { role: "assistant", content: result.reply }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setBusy(false);
      setStep(null);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    void send(input);
  }

  return (
    <main className="layout">
      <section className="chat">
        <header>
          <h1>Study-Abroad AI Counselor</h1>
          <p className="muted">Demo · answers come only from the bundled knowledge base</p>
        </header>

        <div className="messages">
          {messages.map((m, i) => (
            <div key={i} className={`bubble ${m.role}`}>
              {m.content}
            </div>
          ))}
          {busy && <div className="bubble assistant thinking">{step ?? "Thinking"}…</div>}
          {error && <div className="error">{error}</div>}
          <div ref={bottomRef} />
        </div>

        {messages.length === 1 && (
          <div className="suggestions">
            {SUGGESTIONS.map((s) => (
              <button key={s} type="button" onClick={() => void send(s)}>
                {s}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={onSubmit} className="composer">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about universities, visas, costs, scholarships…"
            maxLength={2000}
            disabled={busy}
          />
          <button type="submit" disabled={busy || !input.trim()}>
            Send
          </button>
        </form>
      </section>

      <ProfilePanel last={last} />
    </main>
  );
}
