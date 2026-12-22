import { Icon } from "./icons";
import { useLoad } from "./pages";

const PROFILE_FIELDS = ["full_name", "age", "gender", "state", "category", "occupation", "education_level", "annual_income", "has_bank_account", "owns_pucca_house", "is_income_tax_payer", "is_govt_employee"];

export function completion(profile) {
  return Math.round((100 * PROFILE_FIELDS.filter((k) => profile[k] != null && profile[k] !== "").length) / PROFILE_FIELDS.length);
}

function Ring({ percent }) {
  return (
    <div className="ring" style={{ background: `conic-gradient(var(--marigold) ${percent}%, #ffffff26 0)` }} role="img" aria-label={`Profile ${percent}% complete`}>
      <div><b>{percent}%</b><span>complete</span></div>
    </div>
  );
}

function Stat({ href, icon, value, label, tone }) {
  return (
    <a className={`stat ${tone}`} href={href}>
      <i><Icon name={icon} size={22} /></i>
      <strong>{value ?? "–"}</strong>
      <span>{label}</span>
    </a>
  );
}

export function Home({ user }) {
  const [results] = useLoad("/eligibility");
  const [documents] = useLoad("/documents");
  const [saved] = useLoad("/saved");
  const percent = completion(user.profile);
  const count = (status) => results?.filter((r) => r.status === status).length;
  const top = results?.filter((r) => r.status !== "ineligible").slice(0, 5) || [];
  const categories = Object.entries(
    (results || []).reduce((all, r) => {
      all[r.category] ||= [0, 0];
      all[r.category][0] += r.status === "eligible" ? 1 : 0;
      all[r.category][1] += 1;
      return all;
    }, {}),
  );
  const todo = [
    percent < 100 && { href: "#/profile", icon: "profile", title: "Complete your details", text: "More answers settle more schemes." },
    documents?.length === 0 && { href: "#/documents", icon: "scan", title: "Upload a certificate", text: "An income or community certificate is a good start." },
    documents?.some((d) => d.status === "unverified") && { href: "#/documents", icon: "check", title: "Confirm your documents", text: "Check what was read from them." },
    { href: "#/assistant", icon: "assistant", title: "Ask the AI assistant", text: "Type or speak in English or Tamil." },
    { href: "#/family", icon: "family", title: "Check for your family", text: "Add parents or children." },
  ].filter(Boolean).slice(0, 4);

  return (
    <>
      <section className="welcome">
        <div>
          <h1>Welcome, {user.profile.full_name?.split(" ")[0] || "there"}</h1>
          <p>{results ? `You currently qualify for ${count("eligible")} of ${results.length} schemes.` : "Checking your schemes…"}</p>
          <a className="button gold" href="#/schemes">View my schemes</a>
          <a className="button ghost" href="#/report">Download report</a>
        </div>
        <Ring percent={percent} />
      </section>

      <div className="stats">
        <Stat href="#/schemes" icon="schemes" tone="green" value={count("eligible")} label="Eligible schemes" />
        <Stat href="#/schemes" icon="search" tone="gold" value={count("potentially_eligible")} label="Need more details" />
        <Stat href="#/documents" icon="documents" tone="blue" value={documents?.length} label="Documents uploaded" />
        <Stat href="#/saved" icon="saved" tone="plum" value={saved?.length} label="Saved schemes" />
      </div>

      <div className="columns">
        <section className="panel">
          <h2>Best matches for you</h2>
          {results && top.length === 0 && <p className="muted">No matches yet. Add your details to begin.</p>}
          <ul className="matches">
            {top.map((r) => (
              <li key={r.slug}>
                <a href={`#/scheme/${r.slug}`}><b>{r.name}</b><span>{r.benefits}</span></a>
                <em className={`pill ${r.status}`}>{r.status === "eligible" ? "Eligible" : "May be"}</em>
              </li>
            ))}
          </ul>
        </section>
        <section className="panel">
          <h2>What to do next</h2>
          <ul className="todo">
            {todo.map((item) => (
              <li key={item.title}><a href={item.href}><i><Icon name={item.icon} /></i><span><b>{item.title}</b>{item.text}</span></a></li>
            ))}
          </ul>
        </section>
      </div>

      <div className="columns">
        <section className="panel">
          <h2>Schemes by category</h2>
          {categories.map(([name, [eligible, total]]) => (
            <div className="bar" key={name}>
              <span>{name}</span>
              <div><i style={{ width: `${(100 * eligible) / total}%` }} /></div>
              <b>{eligible}/{total}</b>
            </div>
          ))}
          <p className="muted">Eligible out of total in each category.</p>
        </section>
        <section className="panel">
          <h2>Upcoming dates</h2>
          {saved?.filter((s) => s.days_left !== null).length ? (
            <ul className="matches">
              {saved.filter((s) => s.days_left !== null).slice(0, 4).map((s) => (
                <li key={s.slug}><a href={`#/scheme/${s.slug}`}><b>{s.name}</b></a><em className="pill potentially_eligible">{s.days_left < 0 ? "Passed" : `${s.days_left} days`}</em></li>
              ))}
            </ul>
          ) : (
            <p className="muted">Save a scheme and set a date to see it here.</p>
          )}
        </section>
      </div>
    </>
  );
}

export function AssistantAside({ user }) {
  const abilities = [
    ["schemes", "Checks your eligibility"],
    ["search", "Finds schemes by meaning"],
    ["documents", "Lists missing papers"],
    ["assistant", "Drafts application letters"],
    ["language", "Replies in English, Tamil or Hindi"],
    ["voice", "Listens and reads aloud"],
  ];
  const known = [["Age", user.profile.age], ["Occupation", user.profile.occupation?.replaceAll("_", " ")], ["State", user.profile.state], ["Income", user.profile.annual_income?.toLocaleString("en-IN")]];
  return (
    <div className="side">
      <section className="panel">
        <h2>What it can do</h2>
        <ul className="abilities">{abilities.map(([icon, text]) => <li key={text}><Icon name={icon} size={18} />{text}</li>)}</ul>
      </section>
      <section className="panel">
        <h2>What it knows about you</h2>
        <dl className="known">{known.map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v ?? "Not filled"}</dd></div>)}</dl>
        <a href="#/profile">Edit my details</a>
      </section>
    </div>
  );
}
