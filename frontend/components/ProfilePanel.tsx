import type { ChatResponse } from "@/lib/types";

const COUNTRY_NAMES: Record<string, string> = {
  uk: "United Kingdom",
  usa: "United States",
  canada: "Canada",
  australia: "Australia",
  germany: "Germany",
};

function Row({ label, value, raw = false }: { label: string; value: string | null; raw?: boolean }) {
  const className = !value ? "row-value empty" : raw ? "row-value raw" : "row-value";
  return (
    <div className="row">
      <span className="row-label">{label}</span>
      <span className={className}>{value ?? "not yet known"}</span>
    </div>
  );
}

export default function ProfilePanel({ last }: { last: ChatResponse | null }) {
  const p = last?.profile;
  const lead = last?.lead;

  return (
    <aside className="panel">
      <section>
        <h2>What the counselor knows</h2>
        <Row
          label="Destination"
          value={p?.destinations.length ? p.destinations.map((c) => COUNTRY_NAMES[c]).join(", ") : null}
        />
        <Row label="Level" value={p?.study_level ?? null} />
        <Row label="Subject" value={p?.field_of_study ?? null} />
        <Row
          label="Budget / year"
          value={p?.budget_usd_per_year ? `~$${p.budget_usd_per_year.toLocaleString()}` : null}
        />
        <Row label="Intake" value={p?.intake ?? null} />
        <Row label="English test" value={p?.english_test ?? null} />
        <Row label="Email" value={p?.email ?? null} raw />
      </section>

      <section>
        <h2>Lead score</h2>
        <div className="score">
          <div className={`score-bar ${lead?.status ?? "cold"}`} style={{ width: `${lead?.score ?? 0}%` }} />
        </div>
        <p className="score-label">
          {lead ? `${lead.score}/100 · ${lead.status}` : "0/100 · cold"}
          {last?.handed_off && " · passed to a counselor"}
        </p>
        <ul className="reasons">
          {lead?.reasons.map((r) => <li key={r}>{r}</li>)}
        </ul>
      </section>

      {last && last.sources.length > 0 && (
        <section>
          <h2>Sources for the last answer</h2>
          <ol className="sources">
            {last.sources.map((s) => (
              <li key={s.id}>
                {s.title} <span className="muted">({s.file}, {s.score})</span>
              </li>
            ))}
          </ol>
        </section>
      )}
    </aside>
  );
}
