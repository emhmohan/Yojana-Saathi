import { useEffect, useState } from "react";
import { api, session } from "./api";
import { t } from "./i18n";
import { Icon } from "./icons";
import { PageHead, Scheme, useAction, useLoad } from "./pages";

export function Landing({ onStart }) {
  const [schemes] = useLoad("/schemes");
  const categories = [...new Set(schemes?.map((s) => s.category))];
  return (
    <div className="landing">
      <header className="pitch">
        <div className="topline">
          <div className="brand">Yojana Saathi</div>
          <button className="accent" onClick={() => onStart("login")}>Log in</button>
        </div>
        <div className="hero">
          <div>
            <h1>Discover government benefits. Understand your eligibility. Apply with confidence.</h1>
            <p>An AI assistant that reads your certificates, checks {schemes?.length || "many"} central and Tamil Nadu schemes and prepares your application, in English or Tamil.</p>
            <button className="accent" onClick={() => onStart("register")}>Create a free account</button>
          </div>
          <figure aria-label="Example result">
            <div>
              <b>PM-KISAN Samman Nidhi</b>
              <span>₹6,000 a year for farmer families</span>
            </div>
            <span className="stamp eligible">Eligible</span>
            <figcaption>Example result</figcaption>
          </figure>
        </div>
      </header>
      <main>
        <dl className="numbers">
          {[[schemes?.length || "–", "government schemes"], [categories.length || "–", "categories"], ["3", "languages for AI answers"], ["Free", "to use"]].map(([v, k]) => <div key={k}><dt>{v}</dt><dd>{k}</dd></div>)}
        </dl>
        <section>
          <h2>Everything in one place</h2>
          <div className="features">
            {[
              ["assistant", "AI assistant", "Ask in your own words. It checks schemes and drafts letters."],
              ["scan", "Certificate reading", "Upload a photo and confirm the details it reads."],
              ["schemes", "Clear results", "See every condition you meet or miss, and why."],
              ["documents", "Application helper", "Your details, files and letter ready for the portal."],
              ["family", "Family profiles", "Check schemes for parents and children too."],
              ["voice", "Voice and Tamil", "Speak your question and listen to the answer."],
            ].map(([icon, title, text]) => <article key={title}><i><Icon name={icon} size={24} /></i><h3>{title}</h3><p>{text}</p></article>)}
          </div>
        </section>
        <section>
          <h2>How it works</h2>
          <ol className="how">
            <li><b>Tell us about yourself</b>Type one sentence or fill in a short form.</li>
            <li><b>Upload your certificates</b>They are read for you, and you confirm what was read.</li>
            <li><b>See where you stand</b>Each scheme shows the conditions you meet and miss.</li>
            <li><b>Apply on the official portal</b>With your checklist and a drafted letter.</li>
          </ol>
        </section>
        <section>
          <h2>Schemes covered</h2>
          <div className="chips">{categories.map((c) => <span key={c}>{c}</span>)}</div>
          <ul className="catalogue">
            {schemes?.map((s) => <li key={s.slug}><b>{s.name}</b><span>{s.benefits}</span><a href={s.source_url} target="_blank" rel="noreferrer">Official portal</a></li>)}
          </ul>
        </section>
        <section>
          <h2>Common questions</h2>
          <details><summary>Does this submit my application?</summary><p>No. You apply on the official portal. This helps you find the scheme and prepare.</p></details>
          <details><summary>Does the AI decide whether I qualify?</summary><p>No. Fixed rules decide, so every result can be explained. The AI understands your request, reads documents and explains.</p></details>
          <details><summary>What happens to my documents?</summary><p>The file is not stored. The text read from it is kept with Aadhaar and PAN numbers masked, and you can delete it.</p></details>
        </section>
        <footer>
          Not a government website. Official sources: <a href="https://www.myscheme.gov.in" target="_blank" rel="noreferrer">myScheme</a>, <a href="https://scholarships.gov.in" target="_blank" rel="noreferrer">National Scholarship Portal</a>, <a href="https://www.tn.gov.in" target="_blank" rel="noreferrer">Government of Tamil Nadu</a>.
        </footer>
      </main>
    </div>
  );
}

export function SchemeDetail({ slug, language }) {
  const [results, , error] = useLoad("/eligibility");
  if (error) return <p className="error" role="alert">{error}</p>;
  if (!results) return <p className="muted">Loading…</p>;
  const r = results.find((x) => x.slug === slug);
  if (!r) return <p className="empty">This scheme is not available. <a href="#/search">Find another one</a>.</p>;
  return (
    <>
      <button className="link" onClick={() => history.back()}>Back</button>
      <PageHead title={r.name}>{r.ministry}. {r.level === "state" ? "State scheme." : "Central scheme."}</PageHead>
      <p>{r.description}</p>
      {r.deadline && <p className="hint">Apply by: {r.deadline}</p>}
      <Scheme r={r} language={language} open />
    </>
  );
}

export function Apply({ slug, language }) {
  const [pack, setPack] = useState(null);
  const [letter, setLetter] = useState("");
  const [copied, setCopied] = useState("");
  const [busy, error, run] = useAction();

  const load = () => run(async () => {
    const data = await api(`/schemes/${slug}/prepare`, { method: "POST", body: { language } });
    setPack(data);
    setLetter(data.letter);
  });
  useEffect(() => { load(); }, [slug, language]);

  const copy = (key, text) => navigator.clipboard.writeText(text).then(() => setCopied(key));

  if (error) return <p className="error" role="alert">{error} <button onClick={load}>Try again</button></p>;
  if (!pack) return <p className="muted">Preparing your application…</p>;
  const missing = pack.documents.filter((d) => d.status === "missing" || d.status === "expired");

  return (
    <>
      <button className="link no-print" onClick={() => history.back()}>Back</button>
      <PageHead title={pack.name}>Use this to fill the form on the official portal. You submit it yourself.</PageHead>
      {pack.problems.length > 0 && <p className="hint error">You do not currently meet: {pack.problems.join(", ")}. Check before applying.</p>}
      {pack.to_confirm.length > 0 && <p className="hint">Still to confirm: {pack.to_confirm.join(", ")}. <a href="#/profile">Add your details</a></p>}

      <section className="panel">
        <h2>Your details for the form</h2>
        <ul className="papers">
          {pack.details.map((d) => (
            <li key={d.label}>
              <div><small>{d.label}</small><br />{d.value || <a href="#/profile">Not filled</a>}</div>
              {d.value && <button className="no-print" onClick={() => copy(d.label, d.value)}>{copied === d.label ? "Copied" : "Copy"}</button>}
            </li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <h2>Files to upload ({missing.length} still needed)</h2>
        <ol>
          {pack.documents.map((d) => (
            <li key={d.id}>
              <b>{d.label}</b> {d.status === "available" ? <span className="tag available">Ready</span> : d.status === "unverified" ? <span className="tag unverified">Confirm it</span> : <span className="tag expired">{d.status === "expired" ? "Expired" : "Missing"}</span>}
              <p>{d.why}<br />Get it from: {d.where}<br />Check: {d.check}</p>
            </li>
          ))}
        </ol>
        <p className="hint">Scan each paper flat and well lit. The portal states the file type and size it accepts.</p>
        <a className="no-print" href="#/documents">Upload and check your documents</a>
      </section>

      <section className="panel">
        <h2>Application letter</h2>
        <p>{pack.ai_letter ? "Drafted by AI from your details." : "A basic template, because the AI was busy."} Edit it, and fill anything in [brackets].</p>
        <textarea rows={14} value={letter} onChange={(e) => setLetter(e.target.value)} />
        <div className="no-print">
          <button className="primary" onClick={() => copy("letter", letter)}>{copied === "letter" ? "Copied" : "Copy letter"}</button>
          <button disabled={busy} onClick={load}>{busy ? "Writing…" : "Write again"}</button>
        </div>
      </section>

      <section className="panel">
        <h2>Steps</h2>
        <ol>{pack.steps.map((s) => <li key={s}>{s}</li>)}</ol>
        <p><a href={pack.source_url} target="_blank" rel="noreferrer">Open the official portal</a></p>
      </section>
      <button className="no-print" onClick={() => print()}>Print or save as PDF</button>
    </>
  );
}

const when = (iso) => new Date(iso).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" });

export function History() {
  const [data, reload, error] = useLoad("/history");
  const [busy, actionError, run] = useAction();
  const clear = () => confirm("Clear all saved history?") && run(async () => { await api("/history", { method: "DELETE" }); reload(); });
  return (
    <>
      <PageHead title={t("History")}>Your past eligibility results and questions.</PageHead>
      {(error || actionError) && <p className="error" role="alert">{error || actionError}</p>}
      <section className="panel">
        <h2>Eligibility results</h2>
        {data?.checks.length === 0 && <p className="muted">No results yet. Open My schemes to run a check.</p>}
        {data?.checks.map((c) => (
          <details key={c.at}>
            <summary>{when(c.at)}: {c.matches.filter((m) => m.status === "eligible").length} eligible of {c.checked}</summary>
            <ul>{c.matches.map((m) => <li key={m.slug}><a href={`#/scheme/${m.slug}`}>{m.name}</a> ({m.status === "eligible" ? "eligible" : "may be eligible"})</li>)}</ul>
          </details>
        ))}
      </section>
      <section className="panel">
        <h2>Questions asked</h2>
        {data?.questions.length === 0 && <p className="muted">Nothing asked yet.</p>}
        {data?.questions.map((q) => <details key={q.at}><summary>{q.question}</summary><p className="answer">{q.answer}</p><small>{when(q.at)}</small></details>)}
      </section>
      <button disabled={busy} onClick={clear}>Clear history</button>
    </>
  );
}

export function RecoveryCode({ code }) {
  return (
    <div className="panel assist" role="status">
      <h2>Save your recovery code</h2>
      <p>It is the only way to reset a forgotten password, and it is shown once.</p>
      <p className="code">{code}</p>
      <button onClick={() => navigator.clipboard.writeText(code)}>Copy code</button>
    </div>
  );
}

export function Settings({ user, onLogout }) {
  const [code, setCode] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, error, run] = useAction();

  function changePassword(e) {
    e.preventDefault();
    const form = e.target;
    run(async () => {
      await api("/account/password", { method: "POST", body: Object.fromEntries(new FormData(form)) });
      form.reset();
      setMsg("Password changed.");
    });
  }

  function remove(e) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.target));
    if (!confirm("Delete your account, documents and history permanently?")) return;
    run(async () => {
      await api("/account/delete", { method: "POST", body });
      onLogout();
    });
  }

  return (
    <>
      <PageHead title={t("Settings")}>{user.email}</PageHead>
      {error && <p className="error" role="alert">{error}</p>}
      {msg && <p className="ok" role="status">{msg}</p>}
      <form className="panel stack" onSubmit={changePassword}>
        <h2>Change password</h2>
        <label>Current password<input type="password" name="current_password" required autoComplete="current-password" /></label>
        <label>New password<input type="password" name="new_password" minLength={8} required autoComplete="new-password" /></label>
        <button className="primary" disabled={busy}>Change password</button>
      </form>
      {code ? <RecoveryCode code={code} /> : (
        <section className="panel">
          <h2>Recovery code</h2>
          <p>Get a new one if you lost yours. The old code stops working.</p>
          <button disabled={busy} onClick={() => run(async () => setCode((await api("/account/recovery-code", { method: "POST" })).recovery_code))}>Get a new code</button>
        </section>
      )}
      {user.role !== "admin" && (
        <form className="panel stack" onSubmit={remove}>
          <h2>Delete account</h2>
          <p>This removes your details, documents and history. It cannot be undone.</p>
          <label>Your password<input type="password" name="password" required /></label>
          <button className="danger" disabled={busy}>Delete my account</button>
        </form>
      )}
    </>
  );
}

function Bars({ title, rows, empty }) {
  const max = Math.max(1, ...rows.map((r) => r[1]));
  return (
    <section className="panel">
      <h2>{title}</h2>
      {rows.length === 0 && <p className="muted">{empty}</p>}
      {rows.map(([label, n]) => (
        <div className="bar" key={label}>
          <span>{label}</span>
          <i style={{ width: `${(n / max) * 100}%` }} />
          <b>{n}</b>
        </div>
      ))}
    </section>
  );
}

export function AdminInsights({ version }) {
  const [stats, setStats] = useState(null);
  const [logs, setLogs] = useState([]);
  useEffect(() => {
    if (!session.token) return;
    api("/admin/stats").then(setStats).catch(() => {});
    api("/admin/audit-logs").then(setLogs).catch(() => {});
  }, [version]);
  if (!stats) return null;
  const counts = [["Users", stats.users], ["Active schemes", stats.schemes], ["Archived", stats.archived], ["Documents", stats.documents], ["Saved checks", stats.checks], ["Questions", stats.questions]];
  return (
    <>
      <dl className="found panel">{counts.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <Bars title="Most matched schemes" rows={stats.top_matched} empty="No eligibility checks yet." />
      <Bars title="Schemes by category" rows={stats.categories} empty="No schemes." />
      <details className="panel">
        <summary>Audit log ({logs.length})</summary>
        <ul>{logs.map((l) => <li key={l.at}>{when(l.at)}: {l.admin} {l.action} {l.target}</li>)}</ul>
      </details>
    </>
  );
}
