import { useEffect, useState } from "react";
import { api } from "./api";
import { PageHead, ProfilePage, Scheme, useAction, useLoad } from "./pages";

const STATUS = { eligible: "Eligible", potentially_eligible: "May be eligible", ineligible: "Not eligible" };

export function Family({ language }) {
  const [members, reload, loadError] = useLoad("/family");
  const [selected, setSelected] = useState(null);
  const [results, setResults] = useState(null);
  const [busy, error, run] = useAction();
  const member = members?.find((m) => m.id === selected);

  function add(e) {
    e.preventDefault();
    const form = e.target;
    run(async () => {
      const m = await api("/family", { method: "POST", body: Object.fromEntries(new FormData(form)) });
      form.reset();
      await reload();
      open(m.id);
    });
  }

  function open(id) {
    setSelected(id);
    setResults(null);
  }

  const check = (id) => run(async () => setResults(await api(`/family/${id}/eligibility`)));
  const remove = (m) => confirm(`Remove ${m.name}?`) && run(async () => {
    await api(`/family/${m.id}`, { method: "DELETE" });
    open(null);
    reload();
  });

  return (
    <>
      <PageHead title="Family">Check schemes for your parents, spouse or children.</PageHead>
      {(error || loadError) && <p className="error" role="alert">{error || loadError}</p>}
      <form className="panel askbar" onSubmit={add}>
        <input name="name" placeholder="Name" aria-label="Name" required maxLength={60} />
        <input name="relation" placeholder="Relation, such as mother" aria-label="Relation" required maxLength={30} />
        <button className="primary" disabled={busy}>Add member</button>
      </form>
      <div className="chips">
        {members?.map((m) => <button key={m.id} aria-pressed={m.id === selected} className={m.id === selected ? "primary" : ""} onClick={() => open(m.id)}>{m.name} ({m.relation})</button>)}
      </div>
      {members?.length === 0 && <p className="empty">No family members yet.</p>}
      {member && (
        <>
          <ProfilePage
            key={member.id}
            user={member}
            title={`${member.name}'s details`}
            savePath={`/family/${member.id}/profile`}
            onSaved={() => { reload(); check(member.id); }}
          />
          <p>
            <button className="accent" disabled={busy} onClick={() => check(member.id)}>Check schemes for {member.name}</button>
            <button onClick={() => remove(member)}>Remove member</button>
          </p>
          {results && (
            <>
              <h2>{results.filter((r) => r.status === "eligible").length} schemes {member.name} qualifies for</h2>
              {results.filter((r) => r.status !== "ineligible").map((r) => <Scheme key={r.slug} r={r} language={language} forFamily />)}
            </>
          )}
        </>
      )}
    </>
  );
}

function left(days) {
  if (days === null) return "No date set";
  if (days < 0) return `Date passed ${-days} days ago`;
  return days === 0 ? "Today" : `${days} days left`;
}

export function Saved() {
  const [rows, reload, error] = useLoad("/saved");
  const [busy, actionError, run] = useAction();
  const setDate = (slug, value) => run(async () => { await api(`/saved/${slug}`, { method: "PUT", body: { remind_on: value || null } }); reload(); });
  const remove = (slug) => run(async () => { await api(`/saved/${slug}`, { method: "DELETE" }); reload(); });

  return (
    <>
      <PageHead title="Saved schemes">Set the date you want to apply by. The soonest is listed first.</PageHead>
      {(error || actionError) && <p className="error" role="alert">{error || actionError}</p>}
      {rows?.length === 0 && <p className="empty">Nothing saved. Press Save on any scheme in <a href="#/schemes">My schemes</a>.</p>}
      {rows?.map((r) => (
        <article className="panel" key={r.slug}>
          <h2><a href={`#/scheme/${r.slug}`}>{r.name}</a></h2>
          <p className={r.days_left !== null && r.days_left <= 7 ? "error" : "muted"}>{left(r.days_left)}{r.deadline && `. Official date: ${r.deadline}`}</p>
          <div className="askbar">
            <label>My reminder date<input type="date" defaultValue={r.remind_on || ""} onChange={(e) => setDate(r.slug, e.target.value)} /></label>
            <button disabled={busy} onClick={() => remove(r.slug)}>Remove</button>
          </div>
        </article>
      ))}
    </>
  );
}

export function Compare() {
  const [results, , error] = useLoad("/eligibility");
  const [picked, setPicked] = useState(["", "", ""]);
  const chosen = picked.map((slug) => results?.find((r) => r.slug === slug)).filter(Boolean);
  const rows = [
    ["Your result", (r) => STATUS[r.status]],
    ["Benefit", (r) => r.benefits],
    ["Run by", (r) => r.ministry],
    ["You meet", (r) => r.passed.join(", ") || "Nothing yet"],
    ["You do not meet", (r) => r.failed.join(", ") || "Nothing"],
    ["To confirm", (r) => r.unknown.join(", ") || "Nothing"],
    ["Documents", (r) => r.documents.map((d) => d.label).join(", ")],
    ["Official site", (r) => <a href={r.source_url} target="_blank" rel="noreferrer">Open</a>],
  ];

  return (
    <>
      <PageHead title="Compare schemes">Choose two or three to see them side by side.</PageHead>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="askbar">
        {picked.map((value, i) => (
          <select key={i} aria-label={`Scheme ${i + 1}`} value={value} onChange={(e) => setPicked(picked.map((v, j) => (j === i ? e.target.value : v)))}>
            <option value="">Choose a scheme</option>
            {results?.map((r) => <option key={r.slug} value={r.slug}>{r.name}</option>)}
          </select>
        ))}
      </div>
      {chosen.length >= 2 && (
        <div className="panel scroll">
          <table className="compare">
            <thead><tr><th />{chosen.map((r, i) => <th key={i}>{r.name}</th>)}</tr></thead>
            <tbody>{rows.map(([label, get]) => <tr key={label}><th>{label}</th>{chosen.map((r, i) => <td key={i}>{get(r)}</td>)}</tr>)}</tbody>
          </table>
        </div>
      )}
    </>
  );
}

export function FeedbackButtons({ question, answer }) {
  const [sent, setSent] = useState(false);
  const [busy, error, run] = useAction();
  const send = (helpful) => {
    const comment = helpful ? "" : prompt("What was wrong? (optional)");
    if (comment === null) return;
    run(async () => {
      await api("/feedback", { method: "POST", body: { question, answer: answer.slice(0, 4000), helpful, comment: comment.slice(0, 500) } });
      setSent(true);
    });
  };
  if (sent) return <span className="ok">Thank you for the feedback.</span>;
  return (
    <span>
      <button disabled={busy} onClick={() => send(true)}>Helpful</button>
      <button disabled={busy} onClick={() => send(false)}>Not right</button>
      {error && <span className="error">{error}</span>}
    </span>
  );
}

export function AdminFeedback() {
  const [data, setData] = useState(null);
  useEffect(() => { api("/admin/feedback").then(setData).catch(() => {}); }, []);
  if (!data) return null;
  return (
    <details className="panel">
      <summary>Answer feedback: {data.helpful} helpful, {data.not_helpful} not right</summary>
      {data.recent.map((f) => (
        <div key={f.at}>
          <p><b>{f.helpful ? "Helpful" : "Not right"}:</b> {f.question}</p>
          {f.comment && <p className="hint">{f.comment}</p>}
          <p className="muted answer">{f.answer}</p>
        </div>
      ))}
    </details>
  );
}

export function Report({ user }) {
  const [results, , error] = useLoad("/eligibility");
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!results) return <p className="muted">Preparing your report…</p>;
  const groups = [["eligible", "Schemes you are eligible for"], ["potentially_eligible", "Schemes you may be eligible for"]];
  return (
    <div className="report">
      <button className="link no-print" onClick={() => history.back()}>Back</button>
      <PageHead title="Eligibility report">
        {user.profile.full_name || user.email}, {new Date().toLocaleDateString("en-IN", { dateStyle: "long" })}. A preliminary check, not an official approval.
      </PageHead>
      <button className="primary no-print" onClick={() => print()}>Download as PDF</button>
      <p className="muted no-print">In the print window, choose "Save as PDF".</p>
      {groups.map(([status, title]) => {
        const rows = results.filter((r) => r.status === status);
        return (
          <section key={status}>
            <h2>{title} ({rows.length})</h2>
            {rows.map((r) => (
              <article className="panel" key={r.slug}>
                <h2>{r.name}</h2>
                <p>{r.benefits}</p>
                <p><b>You meet:</b> {r.passed.join(", ") || "nothing confirmed yet"}</p>
                {r.unknown.length > 0 && <p><b>To confirm:</b> {r.unknown.join(", ")}</p>}
                <p><b>Documents still needed:</b> {r.documents.filter((d) => d.status === "missing" || d.status === "expired").map((d) => d.label).join(", ") || "none"}</p>
                <p><b>Apply at:</b> {r.source_url}</p>
              </article>
            ))}
          </section>
        );
      })}
    </div>
  );
}

export function Accuracy() {
  const [report, setReport] = useState(null);
  const [busy, error, run] = useAction();
  return (
    <div className="panel">
      <h2>Accuracy test</h2>
      <p>Runs labelled sample profiles, generated documents and search queries through the system.</p>
      <button className="primary" disabled={busy} onClick={() => run(async () => setReport(await api("/admin/accuracy", { method: "POST" })))}>
        {busy ? "Testing…" : "Run accuracy test"}
      </button>
      {error && <p className="error" role="alert">{error}</p>}
      {report && (
        <>
          <table className="compare">
            <tbody>
              {report.sections.map((s) => (
                <tr key={s.name}><th>{s.name}</th><td>{s.passed} of {s.total}</td><td>{Math.round((100 * s.passed) / s.total)}%</td></tr>
              ))}
            </tbody>
          </table>
          {report.sections.flatMap((s) => s.failures).map((f) => <p className="hint" key={f}>{f}</p>)}
          <p className="muted">Search mode: {report.search_mode === "gemini" ? "Gemini vectors" : "keyword"}. Documents are clean generated images, so real photos will score lower.</p>
        </>
      )}
    </div>
  );
}
