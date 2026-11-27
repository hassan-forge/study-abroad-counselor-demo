import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Study-Abroad AI Counselor",
  description: "Multi-agent RAG counselor demo: LangGraph, Qdrant, FastAPI and Next.js.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
