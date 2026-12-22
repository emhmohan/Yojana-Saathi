import { useEffect, useRef, useState } from "react";
import { api, session } from "./api";
import { t } from "./i18n";
import { AdminInsights } from "./more";
import { Accuracy, AdminFeedback, FeedbackButtons } from "./extras";
import { canListen, canSpeak, listen, speak } from "./voice";

const YESNO = [["", "Not answered"], ["true", "Yes"], ["false", "No"]];
const nice = (v) => v.charAt(0).toUpperCase() + v.slice(1).replaceAll("_", " ");
const opts = (...values) => [["", "Not answered"], ...values.map((v) => [v, ["sc", "st", "obc", "ews"].includes(v) ? v.toUpperCase() : nice(v)])];

const SECTIONS = [
  ["About you", [
    ["full_name", "Full name", "text"],
    ["age", "Age", "number"],
    ["gender", "Gender", opts("male", "female", "other")],
    ["state", "State", "text"],
    ["district", "District", "text"],
    ["category", "Category", opts("general", "obc", "sc", "st", "ews")],
    ["is_minority", "Minority community?", "bool"],
    ["is_disabled", "Person with a disability?", "bool"],
  ]],
  ["Work and study", [
    ["occupation", "Occupation", opts("student", "farmer", "entrepreneur", "artisan", "street_vendor", "salaried", "unemployed", "other")],
    ["education_level", "Education level", opts("none", "below_class_9", "class_9_10", "class_11_12", "diploma", "undergraduate", "postgraduate")],
    ["marks_percent", "Last exam marks (%)", "number"],
    ["studied_govt_school", "Studied class 6 to 12 in a government school?", "bool"],
    ["land_hectares", "Farm land (hectares)", "number"],
    ["is_govt_employee", "Government employee?", "bool"],
  ]],
  ["Money and household", [
    ["annual_income", "Family income per year (₹)", "number"],
    ["is_income_tax_payer", "Do you pay income tax?", "bool"],
    ["is_bpl", "Below poverty line household?", "bool"],
    ["secc_listed", "On the PM-JAY beneficiary list?", "bool"],
    ["owns_pucca_house", "Family owns a pucca house?", "bool"],
    ["has_bank_account", "Do you have a bank account?", "bool"],
    ["has_lpg_connection", "Household has LPG?", "bool"],
  ]],
];
const FIELDS = SECTIONS.flatMap((s) => s[1]);
const fieldLabel = (key) => FIELDS.find((f) => f[0] === key)?.[1].replace("?", "") || key;
const show = (v) => (v === true ? "Yes" : v === false ? "No" : typeof v === "string" ? nice(v) : v.toLocaleString("en-IN"));

export function useLoad(path) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const reload = () => api(path).then(setData).catch((e) => setError(e.message));
  useEffect(() => { reload(); }, [path]);
  return [data, reload, error];
}

/** Runs one request at a time and keeps its error. */
export function useAction() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function run(fn) {
    setBusy(true);
    setError("");
    try {
      await fn();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }
  return [busy, error, run];
}

export function PageHead({ title, children }) {
  return (
    <div className="pagehead">
      <h1>{t(title)}</h1>
      {children && <p>{children}</p>}
    </div>
  );
}

export function Auth({ start, onLogin }) {
  const [mode, setMode] = useState(start === "register" ? "register" : "login");
  const [msg, setMsg] = useState("");
  const [busy, error, run] = useAction();

  function submit(e) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.target));
    setMsg("");
    run(async () => {
      if (mode === "reset") {
        const res = await api("/auth/reset-password", { method: "POST", body });
        setMsg(`Password changed. Your new recovery code is ${res.recovery_code}. Save it now.`);
        setMode("login");
        return;
      }
      const res = await api(`/auth/${mode}`, { method: "POST", body });
      session.token = res.token;
      onLogin(res.user, res.recovery_code);
    });
  }

  const title = { login: "Log in", register: "Create your account", reset: "Reset your password" }[mode];
  return (
    <div className="auth">
      <section className="pitch">
        <a className="brand" href="#/">Yojana Saathi</a>
        <h1>Which government schemes are yours to claim?</h1>
        <p>Tell us about yourself or upload a certificate. See what you qualify for, the reason, and the papers you still need.</p>
      </section>
      <section className="signin">
        <form onSubmit={submit} key={mode}>
          <h2>{t(title)}</h2>
          {mode === "register" && <label>{t("Full name")}<input name="full_name" required autoComplete="name" /></label>}
          <label>{t("Email")}<input name="email" type="email" required autoComplete="email" /></label>
          {mode === "reset" && <label>Recovery code<input name="recovery_code" required /></label>}
          <label>{mode === "reset" ? "New password" : t("Password")}<input name={mode === "reset" ? "new_password" : "password"} type="password" minLength={8} required placeholder="At least 8 characters" autoComplete={mode === "login" ? "current-password" : "new-password"} /></label>
          <button className="primary" disabled={busy}>{mode === "login" ? t("Log in") : mode === "register" ? t("Create account") : "Reset password"}</button>
          {error && <p className="error" role="alert">{error}</p>}
          {msg && <p className="ok" role="status">{msg}</p>}
          <button type="button" className="link" onClick={() => setMode(mode === "login" ? "register" : "login")}>
            {mode === "login" ? "New here? Create an account" : "I already have an account"}
          </button>
          {mode === "login" && <button type="button" className="link" onClick={() => setMode("reset")}>Forgot password</button>}
        </form>
      </section>
    </div>
  );
}

function toForm(profile) {
  return Object.fromEntries(FIELDS.map(([k]) => [k, profile[k] == null ? "" : String(profile[k])]));
}

function toProfile(form) {
  return Object.fromEntries(
    FIELDS.map(([k, , type]) => {
      const v = form[k];
      if (v === "") return [k, null];
      if (type === "number") return [k, Number(v)];
      if (type === "bool") return [k, v === "true"];
      return [k, v];
    }),
  );
}

function FoundFields({ fields }) {
  return <dl className="found">{Object.entries(fields).map(([k, v]) => <div key={k}><dt>{fieldLabel(k)}</dt><dd>{show(v)}</dd></div>)}</dl>;
}

export function ProfilePage({ user, onSaved, goResults, title = "My details", savePath = "/profile" }) {
  const [form, setForm] = useState(() => toForm(user.profile));
  const [story, setStory] = useState("");
  const [found, setFound] = useState(null);
  const [saved, setSaved] = useState(false);
  const [reading, readError, read] = useAction();
  const [saving, saveError, save] = useAction();
  const answered = FIELDS.filter(([k]) => form[k] !== "").length;

  const update = (values) => { setForm((f) => ({ ...f, ...values })); setSaved(false); };

  function understand() {
    read(async () => setFound((await api("/profile/from-text", { method: "POST", body: { text: story } })).fields));
  }

  function accept() {
    update(Object.fromEntries(Object.entries(found).map(([k, v]) => [k, String(v)])));
    setFound(null);
    setStory("");
  }

  function submit(e) {
    e.preventDefault();
    save(async () => {
      onSaved(await api(savePath, { method: "PUT", body: toProfile(form) }));
      setSaved(true);
    });
  }

  return (
    <>
      <PageHead title={title}>Skip anything you are unsure of. A blank is treated as unknown, never as "no".</PageHead>

      <section className="panel assist">
        <h2>Describe yourself in one go</h2>
        <p>Type in English, Tamil or Hindi. Gemini fills the form, and you check it before saving.</p>
        <textarea rows={3} maxLength={1500} value={story} onChange={(e) => setStory(e.target.value)} placeholder="I am a 20 year old SC woman studying B.Sc. My family earns about 1.8 lakh a year." />
        <button className="accent" disabled={reading || story.trim().length < 10} onClick={understand}>{reading ? "Reading…" : "Fill the form for me"}</button>
        {readError && <p className="error" role="alert">{readError}</p>}
        {found && (Object.keys(found).length ? (
          <>
            <FoundFields fields={found} />
            <button className="primary" onClick={accept}>Use these answers</button>
            <button onClick={() => setFound(null)}>Discard</button>
          </>
        ) : <p>No details were found. Mention your age, work and family income.</p>)}
      </section>

      <form onSubmit={submit}>
        {SECTIONS.map(([title, fields]) => (
          <fieldset key={title} className="panel">
            <legend>{t(title)}</legend>
            {fields.map(([key, label, type]) => {
              const props = { value: form[key], onChange: (e) => update({ [key]: e.target.value }) };
              const options = type === "bool" ? YESNO : Array.isArray(type) ? type : null;
              return (
                <label key={key}>
                  {t(label)}
                  {options ? (
                    <select {...props}>{options.map(([v, text]) => <option key={v} value={v}>{t(text)}</option>)}</select>
                  ) : (
                    <input type={type} min={type === "number" ? 0 : undefined} step="any" {...props} />
                  )}
                </label>
              );
            })}
          </fieldset>
        ))}
        <div className="savebar">
          <div>
            <span>{answered} of {FIELDS.length} answered</span>
            <progress max={FIELDS.length} value={answered} />
          </div>
          <button className="primary" disabled={saving}>{t("Save details")}</button>
          {saved && <button type="button" className="accent" hidden={!goResults} onClick={goResults}>{t("See my schemes")}</button>}
          {saveError && <p className="error" role="alert">{saveError}</p>}
        </div>
      </form>
    </>
  );
}

const DOC_TYPES = ["aadhaar", "pan", "income_certificate", "caste_certificate", "marksheet", "bank_passbook", "land_record", "ration_card", "disability_certificate", "domicile"];

export function Documents({ user, onSaved }) {
  const [docs, reload, loadError] = useLoad("/documents");
  const [busy, error, run] = useAction();
  const [fileName, setFileName] = useState("");
  const [msg, setMsg] = useState("");

  function upload(e) {
    e.preventDefault();
    const formElement = e.target;
    const data = new FormData(formElement);
    const type = data.get("doc_type");
    data.delete("doc_type");
    setMsg("");
    run(async () => {
      await api(`/documents?doc_type=${type}`, { method: "POST", body: data });
      formElement.reset();
      setFileName("");
      reload();
    });
  }

  // Extracted values only reach the profile after the user confirms them.
  const apply = (id, fields) => run(async () => {
    onSaved(await api(`/documents/${id}/verify`, { method: "POST", body: { fields } }));
    setMsg("Confirmed and added to your details.");
    reload();
  });

  return (
    <>
      <PageHead title="Documents">Upload a certificate and its details are read for you. The file is not stored. Aadhaar and PAN numbers are masked before the text is saved or sent to Gemini.</PageHead>
      <form className="panel" onSubmit={upload}>
        <label className="drop">
          <b>{fileName || t("Choose a photo or PDF")}</b>
          <span>Or drag it here. Up to 4 MB.</span>
          <input type="file" name="file" accept="image/*,.pdf" required onChange={(e) => setFileName(e.target.files[0]?.name || "")} />
        </label>
        <div className="row">
          <select name="doc_type" aria-label="Document type">
            <option value="">Detect the type for me</option>
            {DOC_TYPES.map((t) => <option key={t} value={t}>{nice(t)}</option>)}
          </select>
          <button className="primary" disabled={busy}>{busy ? "Reading…" : t("Upload and read")}</button>
        </div>
      </form>
      {(error || loadError) && <p className="error" role="alert">{error || loadError}</p>}
      {msg && <p className="ok" role="status">{msg}</p>}
      {docs?.length === 0 && <p className="empty">Nothing uploaded yet. An income or caste certificate is a good place to start.</p>}
      {docs?.map((d) => (
        <article className="panel" key={d.id}>
          <h2>{nice(d.doc_type)} <span className={`tag ${d.status}`}>{t(DOC_STATUS[d.status])}</span></h2>
          <p className="muted">{d.filename}{d.expires && `, valid until ${d.expires}`}</p>
          {d.confidence < 60 && <p className="hint">The text was hard to read ({d.confidence}% confidence). Check each value carefully.</p>}
          {Object.keys(d.fields).length ? (
            <form onSubmit={(e) => { e.preventDefault(); apply(d.id, typed(Object.fromEntries(new FormData(e.target)))); }}>
              <div className="found">
                {Object.entries(d.fields).map(([k, v]) => <Field key={k} name={k} value={v} />)}
              </div>
              <button className="primary" disabled={busy}>{t("Confirm and add to my details")}</button>
            </form>
          ) : (
            <p>No details could be read. <button disabled={busy} onClick={() => apply(d.id, {})}>Mark as checked</button></p>
          )}
          <button onClick={() => run(async () => { await api(`/documents/${d.id}`, { method: "DELETE" }); reload(); })}>{t("Delete")}</button>
          <details><summary>Text read from the file</summary><pre>{d.text || "(none)"}</pre></details>
        </article>
      ))}
    </>
  );
}

const DOC_STATUS = { available: "Available", unverified: "Uploaded, not confirmed", expired: "Expired", missing: "Missing" };

/** An editable value read from a document. */
function Field({ name, value }) {
  const type = FIELDS.find((f) => f[0] === name)?.[2];
  const options = type === "bool" ? YESNO : Array.isArray(type) ? type : null;
  return (
    <label>
      {fieldLabel(name)}
      {options ? (
        <select name={name} defaultValue={String(value)}>{options.map(([v, label]) => <option key={v} value={v}>{label}</option>)}</select>
      ) : (
        <input name={name} type={type === "number" ? "number" : "text"} step="any" defaultValue={value} />
      )}
    </label>
  );
}

function typed(values) {
  const all = toProfile(Object.fromEntries(FIELDS.map(([k]) => [k, values[k] ?? ""])));
  return Object.fromEntries(Object.keys(values).map((k) => [k, all[k]]));
}

const STATUS = { eligible: "Eligible", potentially_eligible: "May be eligible", ineligible: "Not eligible" };

export function Scheme({ r, language, open, forFamily }) {
  const [text, setText] = useState("");
  const [kept, setKept] = useState(false);
  const [busy, error, run] = useAction();
  const missing = r.documents.filter((d) => !d.uploaded);

  const explain = () => run(async () => setText((await api(`/schemes/${r.slug}/explain`, { method: "POST", body: { language } })).text));

  return (
    <article className={`scheme ${r.status}`}>
      <header>
        <div>
          <p className="muted">{r.category}</p>
          <h2><a href={`#/scheme/${r.slug}`}>{r.name}</a></h2>
          <p>{r.benefits}</p>
        </div>
        <span className={`stamp ${r.status}`}>{t(STATUS[r.status])}</span>
      </header>
      <ul className="reasons">
        {r.failed.map((x) => <li key={x} className="no">{x}</li>)}
        {r.unknown.map((x) => <li key={x} className="maybe">{x}</li>)}
        {r.passed.map((x) => <li key={x} className="yes">{x}</li>)}
      </ul>
      {r.missing_fields.length > 0 && r.status !== "ineligible" && <p className="hint">To confirm, add to your details: {r.missing_fields.map(fieldLabel).join(", ")}</p>}
      {r.next_steps.length > 0 && (
        <details>
          <summary>{r.status === "eligible" ? "What to do next" : "What can change my result?"}</summary>
          <ul>{r.next_steps.map((s) => <li key={s}>{s}</li>)}</ul>
        </details>
      )}
      <details open={open}>
        <summary>{t("Papers and steps")}{missing.length > 0 && ` (${missing.length} missing)`}</summary>
        <ul className="papers">{r.documents.map((d) => <li key={d.id} className={d.status}>{d.label}<span>{d.status === "missing" ? <a href="#/documents">{t("Missing")}</a> : t(DOC_STATUS[d.status])}</span></li>)}</ul>
        <ol>{r.steps.map((s) => <li key={s}>{s}</li>)}</ol>
        {r.notes && <p className="hint">{r.notes}</p>}
      </details>
      <div className="actions">
        {!forFamily && <button disabled={kept} onClick={() => run(async () => { await api(`/saved/${r.slug}`, { method: "PUT", body: {} }); setKept(true); })}>{kept ? "Saved" : "Save"}</button>}
        {!forFamily && r.status !== "ineligible" && <a className="button" href={`#/apply/${r.slug}`}>Prepare application</a>}
        {!forFamily && <button onClick={explain} disabled={busy}>{busy ? "Writing…" : t("Explain in simple words")}</button>}
        <a href={r.source_url} target="_blank" rel="noreferrer">{t("Official portal")}</a>
        {!open && <a href={`#/scheme/${r.slug}`}>{t("View details")}</a>}
        <small>{r.last_verified ? `Checked by admin on ${r.last_verified}` : "Not yet checked by admin"}</small>
      </div>
      {error && <p className="error" role="alert">{error}</p>}
      {text && canSpeak && <button onClick={() => speak(text, language)}>Listen</button>}
      {text && <div className="ai" lang={language === "Tamil" ? "ta" : language === "Hindi" ? "hi" : "en"}><p>{text}</p><small>Written by Gemini from the details above.</small></div>}
    </article>
  );
}

export function Eligibility({ language, goProfile }) {
  const [results, , loadError] = useLoad("/eligibility");
  const [filter, setFilter] = useState(null);
  const [plan, setPlan] = useState("");
  const [busy, error, run] = useAction();
  if (loadError) return <p className="error" role="alert">{loadError}</p>;
  if (!results) return <p className="muted">Checking your details against each scheme…</p>;

  const count = (s) => results.filter((r) => r.status === s).length;
  const active = filter || (count("eligible") ? "eligible" : "potentially_eligible");
  const shown = results.filter((r) => r.status === active);

  return (
    <>
      <PageHead title={count("eligible") ? `You qualify for ${count("eligible")} scheme${count("eligible") > 1 ? "s" : ""}` : "Your schemes"}>
        {results.length} schemes checked against your details by fixed rules.{" "}
        {count("potentially_eligible") > 0 && <button className="link" onClick={goProfile}>Add more details to settle the uncertain ones</button>}
      </PageHead>

      <div className="tally" role="group" aria-label="Filter by result">
        {Object.entries(STATUS).map(([k, label]) => (
          <button key={k} className={k} style={{ flexGrow: Math.max(count(k), 1) }} aria-pressed={active === k} onClick={() => setFilter(k)}>
            <strong>{count(k)}</strong>{t(label)}
          </button>
        ))}
      </div>

      <p><a href="#/report">Download my eligibility report</a></p>

      <section className="panel assist">
        <h2>{t("Your action plan")}</h2>
        <p>Which schemes to apply for first, and which papers to collect.</p>
        <button className="accent" disabled={busy} onClick={() => run(async () => setPlan((await api("/advice", { method: "POST", body: { language } })).text))}>
          {busy ? "Writing…" : plan ? "Write it again" : t("Make my plan")}
        </button>
        {error && <p className="error" role="alert">{error}</p>}
        {plan && <div className="ai"><p>{plan}</p><small>Written by Gemini. Check each scheme below before acting.</small></div>}
      </section>

      {shown.length === 0 && <p className="empty">No scheme has this result. Choose another one above.</p>}
      {shown.map((r) => <Scheme key={r.slug} r={r} language={language} />)}
    </>
  );
}

export function Search({ language }) {
  const [results, setResults] = useState(null);
  const [q, setQ] = useState("");
  const [busy, error, run] = useAction();

  function search(text) {
    setQ(text);
    run(async () => setResults(await api(`/search?q=${encodeURIComponent(text)}`)));
  }

  return (
    <>
      <PageHead title="Find a scheme">Say what you need in your own words.</PageHead>
      <form className="askbar" onSubmit={(e) => { e.preventDefault(); search(q); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="What do you need?" placeholder="Money to start a tailoring shop" required />
        <button className="primary" disabled={busy}>{busy ? "Searching…" : "Search"}</button>
      </form>
      {!results && <div className="chips">{["Scholarship for college", "Help for farmers", "Pension in old age", "House for my family"].map((t) => <button key={t} onClick={() => search(t)}>{t}</button>)}</div>}
      {error && <p className="error" role="alert">{error}</p>}
      {results?.length === 0 && <p className="empty">Nothing matched. Try naming who it is for, such as student, farmer or shop owner.</p>}
      {results?.map((r) => <Scheme key={r.slug} r={r} language={language} />)}
    </>
  );
}

const STARTERS = [
  "நான் தமிழ்நாட்டில் உள்ள கல்லூரி மாணவி. எனக்கு என்ன உதவித்தொகை கிடைக்கும்?",
  "I am a 30 year old farmer with 3 acres. What can I get?",
  "I am a 20 year old SC woman doing B.Sc. Find scholarships and tell me what papers I lack.",
  "Write an application letter for a MUDRA loan for my tailoring shop.",
];

export function Assistant({ language, user, onSaved }) {
  const [chat, setChat] = useState([]);
  const [q, setQ] = useState("");
  const [busy, error, run] = useAction();
  const end = useRef(null);
  const [hearing, setHearing] = useState(false);
  const [voiceError, setVoiceError] = useState("");
  useEffect(() => { if (chat.length) end.current?.scrollIntoView({ block: "nearest" }); }, [chat]);

  function hear() {
    setHearing(true);
    setVoiceError("");
    listen(language, setQ, (problem) => { setHearing(false); if (problem) setVoiceError(problem); });
  }

  function ask(question) {
    setQ(question);
    run(async () => {
      const history = chat.slice(-3).map((m) => ({ question: m.question, answer: m.answer.slice(0, 4000) }));
      const res = await api("/agent", { method: "POST", body: { question, language, history } });
      setChat((c) => [...c, { question, ...res }]);
      setQ("");
    });
  }

  // What the assistant learned is saved only when the user agrees.
  const keep = (index, fields) => run(async () => {
    onSaved(await api("/profile", { method: "PUT", body: { ...user.profile, ...fields } }));
    setChat((c) => c.map((m, i) => (i === index ? { ...m, saved: true } : m)));
  });

  return (
    <>
      <PageHead title="What do you need help with?">Tell the assistant about yourself or your goal. It searches schemes, checks eligibility, finds missing papers and drafts letters for you.</PageHead>
      <div className="thread" aria-live="polite">
        {chat.map((m, i) => (
          <div key={i} className="turn">
            <p className="you">{m.question}</p>
            <div className="ai">
              {m.steps?.length > 0 && <ul className="steps">{m.steps.map((s, j) => <li key={j}>{s}</li>)}</ul>}
              <p>{m.answer}</p>
              {m.sources.length > 0 && <div className="sources">{m.sources.map((s) => <a key={s.slug} href={s.url} target="_blank" rel="noreferrer">{s.name}</a>)}</div>}
              {Object.keys(m.suggested_fields || {}).length > 0 && (
                <div className="learned">
                  <FoundFields fields={m.suggested_fields} />
                  {m.saved ? <p className="ok">Saved to your details.</p> : <button className="accent" disabled={busy} onClick={() => keep(i, m.suggested_fields)}>Save these to my details</button>}
                </div>
              )}
              <div className="actions">
                <button onClick={() => navigator.clipboard.writeText(m.answer)}>Copy answer</button>
                {canSpeak && <button onClick={() => speak(m.answer, language)}>Listen</button>}
                <FeedbackButtons question={m.question} answer={m.answer} />
              </div>
            </div>
          </div>
        ))}
        {busy && <p className="muted">{t("Working on it…")}</p>}
      </div>
      {chat.length === 0 && !busy && <div className="chips">{STARTERS.map((t) => <button key={t} onClick={() => ask(t)}>{t}</button>)}</div>}
      {(error || voiceError) && <p className="error" role="alert">{error || voiceError}</p>}
      <form className="askbar" ref={end} onSubmit={(e) => { e.preventDefault(); ask(q); }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} aria-label="Your message" placeholder="Type in English, Tamil or Hindi" minLength={3} maxLength={500} required />
        {canListen && <button type="button" className={hearing ? "accent" : ""} disabled={busy || hearing} onClick={hear}>{hearing ? "Listening…" : "Speak"}</button>}
        <button className="primary" disabled={busy}>{t("Send")}</button>
      </form>
    </>
  );
}

const BLANK = { level: "central", state: "", deadline: "", active: true, slug: "", name: "", ministry: "", category: "", description: "", benefits: "", rules: [{ label: "Age 18 or above", field: "age", op: "gte", value: 18 }], documents: ["aadhaar"], steps: [], source_url: "https://", notes: "", last_verified: null };

export function Admin() {
  const [schemes, reload] = useLoad("/admin/schemes");
  const [version, setVersion] = useState(0);
  const [text, setText] = useState("");
  const [msg, setMsg] = useState("");
  const [busy, error, run] = useAction();
  const refresh = () => { reload(); setVersion((v) => v + 1); };

  function draft(e) {
    e.preventDefault();
    const body = Object.fromEntries(new FormData(e.target));
    setMsg("");
    run(async () => {
      setText(JSON.stringify(await api("/admin/draft-scheme", { method: "POST", body }), null, 2));
      setMsg("Draft ready. Compare every rule with the official text, then save.");
    });
  }

  const save = (body) => run(async () => {
    await api(`/admin/schemes/${body.slug}`, { method: "PUT", body });
    setMsg(`Saved ${body.name}.`);
    setText("");
    refresh();
  });

  function saveText() {
    let body;
    try {
      body = JSON.parse(text);
    } catch {
      setMsg("That is not valid JSON.");
      return;
    }
    save(body);
  }

  const remove = (s) => confirm(`Archive ${s.name}? Users will no longer see it.`) && run(async () => {
    await api(`/admin/schemes/${s.slug}`, { method: "DELETE" });
    refresh();
  });

  return (
    <>
      <PageHead title="Manage schemes">Add, check and archive schemes.</PageHead>
      <AdminInsights version={version} />
      <AdminFeedback />
      <Accuracy />
      <form className="panel assist" onSubmit={draft}>
        <h2>Add a scheme with AI</h2>
        <p>Paste the text from the official page. Gemini writes the eligibility rules for you to check.</p>
        <label>Official page link<input name="source_url" type="url" pattern="https://.*" placeholder="https://" required /></label>
        <label>Scheme text<textarea name="text" rows={5} minLength={100} maxLength={15000} required /></label>
        <button className="accent" disabled={busy}>{busy ? "Working…" : "Draft rules from text"}</button>
      </form>
      <button onClick={() => setText(JSON.stringify(BLANK, null, 2))}>New scheme by hand</button>
      {msg && <p className="ok" role="status">{msg}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {text && (
        <div className="panel">
          <textarea className="code" rows={22} value={text} onChange={(e) => setText(e.target.value)} />
          <button className="primary" disabled={busy} onClick={saveText}>Save scheme</button>
          <button onClick={() => setText("")}>Cancel</button>
        </div>
      )}
      <ul className="admin">
        {schemes?.map((s) => (
          <li key={s.slug}>
            <div>
              <b>{s.name}</b>
              <small>{s.active === false && "Archived. "}{s.last_verified ? `Checked on ${s.last_verified}` : "Not checked"}. <a href={s.source_url} target="_blank" rel="noreferrer">Source</a></small>
            </div>
            <button disabled={busy} onClick={() => save({ ...s, last_verified: new Date().toISOString().slice(0, 10) })}>Mark checked</button>
            <button onClick={() => { setText(JSON.stringify(s, null, 2)); scrollTo(0, 0); }}>Edit</button>
            {s.active === false
              ? <button disabled={busy} onClick={() => save({ ...s, active: true })}>Restore</button>
              : <button onClick={() => remove(s)}>Archive</button>}
          </li>
        ))}
      </ul>
    </>
  );
}
