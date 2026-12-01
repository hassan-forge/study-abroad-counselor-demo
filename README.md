# Study-Abroad AI Counselor

A multi-agent RAG counselor for study-abroad consultancies. It answers a student's first questions from the consultancy's own knowledge base, learns their profile as they chat, scores them as a lead with transparent rules, and hands qualified students to the sales team.

**Built with:** LangGraph · Qdrant · OpenAI · FastAPI · Next.js · Docker · GitHub Actions

![The counselor qualifying a student over three messages](docs/screenshot.png)

<sub>Screenshot taken in offline mode (`LLM_PROVIDER=fake`), which is why the answers quote the guides directly. With an OpenAI key, the model writes the answers from the same retrieved sources.</sub>

> **About this repo.** I built a production version of this system for a study-abroad consultancy. That code and its data belong to the client and stay private. This repository is a public rebuild of the same approach with sample data, so the architecture and the code can be reviewed. [Read the case study](https://github.com/hassan-forge/hassan-forge/blob/main/case-studies/study-abroad-ai-counselor.md).

---

## The problem it solves

Consultancy counselors spend much of their day answering the same first questions: which country, what it costs, how the visa works, which scholarships exist. Most of those students are not ready to apply yet, so the team's time goes on repeat answers instead of on students who are.

This counselor takes the first conversation. It answers only from approved content, says so when it does not know, collects the details a counselor would ask for anyway, and passes on a student only when they are a real lead.

## Features

- [x] 7 agents in one LangGraph graph; profile extraction and intent classification run in parallel
- [x] Answers only from the knowledge base, with numbered citations to the guide sections used
- [x] Says it does not know, instead of guessing, when nothing clears the relevance threshold
- [x] Remembers the student's profile per session: destination, level, subject, budget, intake, English test, email
- [x] Country-aware retrieval that filters Qdrant by the countries in the question or the profile
- [x] Rule-based lead score from 0 to 100, with the reasons behind it
- [x] Hot leads with an email are saved to SQLite and posted to a CRM webhook, once per student
- [x] Server-sent events that report each agent step to the UI as it runs
- [x] Next.js chat with a live student profile and lead-score panel
- [x] Runs fully offline with `LLM_PROVIDER=fake`; Docker Compose for Qdrant, API and web
- [x] 30 tests and CI on every push

## How a message flows

```mermaid
flowchart LR
    U([Student message]) --> P[extract_profile]
    U --> I[classify_intent]
    P --> R{route}
    I --> R
    R -->|question or apply| RET[retrieve<br/>Qdrant]
    RET --> A[answer<br/>grounded, cited]
    R -->|small talk or off topic| D[direct_reply]
    A --> Q[qualify<br/>rule-based score]
    D --> Q
    Q -->|hot + email| H[handoff<br/>save lead, call CRM webhook]
    Q -->|otherwise| F([reply])
    H --> F
```

Each box is one LangGraph node with one job:

| Agent | What it does | Uses the LLM? |
|---|---|---|
| `extract_profile` | Pulls destination, level, subject, budget, intake, English test and email from the latest message, and merges them into what is already known. | Yes, JSON output, validated with Pydantic |
| `classify_intent` | Decides whether the message is a question, a request to apply, small talk or off topic. Runs **in parallel** with `extract_profile`. | Yes |
| `retrieve` | Searches Qdrant, filtered to the countries the student named in this message or chose earlier, plus general content. Drops chunks below a relevance threshold. | Embeddings only |
| `answer` | Writes a short answer from the retrieved chunks only, with `[1]` style citations, and ends with one follow-up question for the most useful missing detail. If nothing relevant was retrieved it says it does not know instead of guessing. | Yes |
| `direct_reply` | Handles greetings and off-topic messages without touching the knowledge base. | Yes |
| `qualify` | Scores the lead from 0 to 100 with plain rules and lists the reasons. | **No** |
| `handoff` | Saves a hot lead with contact details to the database and posts it to a CRM webhook. Runs once per student. | No |

### Design decisions

- **Lead scoring is rules, not AI.** The sales team needs to see exactly why a lead is hot, the business needs to tune thresholds without editing prompts, and the same profile must always get the same score. See [`app/leads/scoring.py`](backend/app/leads/scoring.py).
- **Refuse rather than guess.** Fees, deadlines and visa rules change, and a wrong answer costs a student money. If no chunk clears `MIN_RELEVANCE`, the bot says it does not have verified information and flags it for a counselor.
- **Memory per session.** LangGraph's checkpointer stores each conversation's state by `session_id`, so a detail given in message one shapes the answer in message five. The demo uses the in-memory saver; production would use a persistent one such as Postgres.
- **Retrieval follows the conversation.** A country named in the current question overrides the saved destinations, so a UK student asking "what about Germany?" still gets German answers.
- **One model interface.** Agents call a small `CounselorModel` protocol, never OpenAI directly. An offline implementation (`LLM_PROVIDER=fake`) uses hashing embeddings and regular expressions, so the full graph runs in tests and CI without an API key.
- **Chunk by meaning.** The knowledge base is split on markdown headings, so each chunk is one topic ("UK: Post-study work"), and the title is embedded with the text. Chunk ids are content hashes, so re-ingesting never duplicates points.

## Project structure

```
backend/
  app/
    agents/
      graph.py          # LangGraph wiring, parallel branches, conditional edges
      nodes.py          # the seven agents
      state.py          # conversation state and reducers
    rag/
      chunking.py       # markdown -> chunks with metadata
      store.py          # Qdrant ingest and filtered search
      ingest.py         # CLI: python -m app.rag.ingest
    llm/
      base.py           # CounselorModel protocol
      openai_provider.py
      fake_provider.py  # offline, deterministic
    leads/
      scoring.py        # rule-based qualification and follow-up questions
      store.py          # SQLite + CRM webhook
    counselor.py        # service layer, step streaming
    main.py             # FastAPI: /chat, /chat/stream (SSE), /admin/*
    prompts.py
  tests/                # 30 tests: chunking, retrieval, scoring, full conversations, API
frontend/               # Next.js chat with a live profile and lead-score panel
data/knowledge/         # sample knowledge base: 5 countries, scholarships, tests, documents
docker-compose.yml      # qdrant + api + web
```

## Run it

### With Docker (recommended)

```bash
cp .env.example .env        # add your OPENAI_API_KEY
docker compose up --build
```

Open http://localhost:3000. The API is on http://localhost:8000 with interactive docs at `/docs`. The knowledge base is loaded into Qdrant on first start.

### Without an API key

Set `LLM_PROVIDER=fake` in `.env`. Everything runs offline with rule-based stand-ins. Answers are rough, but every agent, the retrieval and the lead flow work end to end.

### Locally, without Docker

```bash
# API
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
LLM_PROVIDER=fake uvicorn app.main:app --reload     # QDRANT_URL defaults to in-memory

# Web, in a second terminal
cd frontend
npm install
npm run dev
```

### Tests

```bash
cd backend
LLM_PROVIDER=fake pytest
```

The suite drives whole conversations through the real graph: a student gives details over three messages, gets cited answers, crosses the hot threshold, is handed off exactly once, and the lead lands in the database. CI runs lint, tests, a type check and a production build of the frontend on every push.

## API

| Method | Path | Description |
|---|---|---|
| `POST` | `/chat` | `{"message": "...", "session_id": "optional"}` returns the reply, sources, profile, lead score and the agents that ran |
| `POST` | `/chat/stream` | Same, as server-sent events: one `step` event per agent, then a `final` event. The UI uses this to show progress |
| `GET` | `/admin/leads?status=hot` | Qualified leads. Needs the `X-Admin-Token` header |
| `POST` | `/admin/reindex` | Rebuild the vector collection from `data/knowledge` |
| `GET` | `/health` | Liveness check |

Example response from `/chat`:

```json
{
  "session_id": "4f1c...",
  "reply": "Most public universities in Germany do not charge tuition for most programs, but you still pay a semester contribution each term [1]. ... What subject would you like to study?",
  "intent": "question",
  "sources": [{ "id": 1, "title": "Studying in Germany: Tuition fees", "file": "germany.md", "score": 0.61 }],
  "profile": { "destinations": ["germany"], "study_level": "masters", "...": "..." },
  "lead": { "score": 35, "status": "cold", "reasons": ["Destination chosen: Germany", "Study level known: masters"], "missing": ["field_of_study", "..."] },
  "handed_off": false,
  "steps": ["classify_intent", "extract_profile", "retrieve", "answer", "qualify"]
}
```

## What's deliberately not here

- **No auth or multi-tenancy.** One consultancy per deployment. The admin endpoints sit behind a single token.
- **No persistent conversation memory.** The LangGraph checkpointer is in memory, so sessions end on restart. In production it is swapped for the Postgres saver.
- **No LLM in lead scoring.** Rules are explainable to the sales team and tunable without touching prompts.
- **No web search or live fee lookups.** Answers stay inside approved content, because fees and visa rules from a random page are a liability.
- **No hybrid keyword and vector search.** A few hundred chunks do not need it. Add BM25 next to Qdrant if the knowledge base grows into the thousands.
- **No admin UI for leads.** `GET /admin/leads` and the CRM webhook cover it; the team already has a CRM.

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| Answers are short quotes from the guides | You are on `LLM_PROVIDER=fake`. Set `OPENAI_API_KEY` and `LLM_PROVIDER=openai` |
| `OPENAI_API_KEY is not set` on startup | Set the key in `.env`, or run offline with `LLM_PROVIDER=fake` |
| Every answer says it has no verified information | `MIN_RELEVANCE` is too high for your embedding model. Try `0.2` |
| The web app cannot reach the API | `NEXT_PUBLIC_API_URL` is baked in at build time. Rebuild the web image after changing it |
| Edited `data/knowledge` but answers did not change | Call `POST /admin/reindex` with the `X-Admin-Token` header, or remove the Qdrant volume and restart |

## Adapting it to a real consultancy

1. Replace `data/knowledge/*.md` with the consultancy's own content: one file per country or topic, `##` headings per subject, and a front matter block with `country`, `topic` and `source`.
2. Set the budget floors and point values in `app/leads/scoring.py` with the sales team.
3. Point `CRM_WEBHOOK_URL` at the CRM, or at an n8n or Zapier webhook that creates the contact.
4. Swap the in-memory checkpointer for a persistent one and run Qdrant as a managed service or on its own server.

## About the sample data

The files in `data/knowledge` are general guidance written for this demo and were last reviewed in November 2026. Visa rules, fees and post-study work routes change often. They are not official advice, and each file links to the official source to check.

## Author

**Muhammad Hassan**, Forward Deployed AI Engineer. I build AI agents, RAG systems and MCP integrations that run inside a business's own tools.

[Upwork](https://www.upwork.com/freelancers/~01ce9cdccec9e1b9da) · [LinkedIn](https://www.linkedin.com/in/hassanafzal3techy) · [GitHub](https://github.com/hassan-forge)

## License

MIT
