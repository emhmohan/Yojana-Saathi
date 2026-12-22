import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { api, session } from "./api";
import { Compare, Family, Saved } from "./extras";
import { setUiLanguage, t } from "./i18n";
import { Apply, History, Landing, RecoveryCode, SchemeDetail, Settings } from "./more";
import { Admin, Assistant, Auth, Documents, Eligibility, ProfilePage, Search } from "./pages";
import "./styles.css";

const TABS = { assistant: "AI assistant", schemes: "My schemes", profile: "My details", documents: "Documents", family: "Family", saved: "Saved", compare: "Compare", search: "Find a scheme", history: "History", settings: "Settings" };
const readRoute = () => location.hash.replace(/^#\//, "").split("/");
const go = (path) => (location.hash = `/${path}`);

function App() {
  const [user, setUser] = useState(null);
  const [route, setRoute] = useState(readRoute);
  const [language, setLanguage] = useState(() => localStorage.getItem("language") || "English");
  const [loading, setLoading] = useState(!!session.token);
  const [recovery, setRecovery] = useState("");
  setUiLanguage(language);

  useEffect(() => {
    const onHash = () => { setRoute(readRoute()); scrollTo(0, 0); };
    addEventListener("hashchange", onHash);
    return () => removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    if (session.token) api("/me").then(setUser).catch(() => {}).finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="boot">Loading…</p>;
  if (!user) {
    if (route[0] !== "login" && route[0] !== "register") return <Landing onStart={go} />;
    return <Auth key={route[0]} start={route[0]} onLogin={(u, code) => { setUser(u); setRecovery(code || ""); go("assistant"); }} />;
  }

  const tabs = user.role === "admin" ? { ...TABS, admin: "Manage schemes" } : TABS;
  const page = tabs[route[0]] || route[0] === "scheme" || route[0] === "apply" ? route[0] : "assistant";
  const onSaved = (profile) => setUser((u) => ({ ...u, profile }));
  const logout = () => { session.token = null; setUser(null); setRecovery(""); go(""); };

  return (
    <div className="shell" lang={language === "Tamil" ? "ta" : "en"}>
      <aside>
        <div className="brand">Yojana Saathi</div>
        <nav>
          {Object.entries(tabs).map(([key, label]) => (
            <a key={key} href={`#/${key}`} aria-current={page === key ? "page" : undefined}>{t(label)}</a>
          ))}
        </nav>
        <div className="account">
          <label>
            {t("Language")}
            <select value={language} onChange={(e) => { setLanguage(e.target.value); localStorage.setItem("language", e.target.value); }}>
              <option value="English">English</option>
              <option value="Tamil">தமிழ்</option>
              <option value="Hindi">हिन्दी (AI answers)</option>
            </select>
          </label>
          <span>{user.profile.full_name || user.email}</span>
          <button onClick={logout}>{t("Log out")}</button>
        </div>
      </aside>
      <main>
        {recovery && <RecoveryCode code={recovery} />}
        {page === "schemes" && <Eligibility language={language} goProfile={() => go("profile")} />}
        {page === "scheme" && <SchemeDetail key={route[1]} slug={route[1]} language={language} />}
        {page === "apply" && <Apply key={route[1]} slug={route[1]} language={language} />}
        {page === "profile" && <ProfilePage user={user} onSaved={onSaved} goResults={() => go("schemes")} />}
        {page === "documents" && <Documents user={user} onSaved={onSaved} />}
        {page === "family" && <Family language={language} />}
        {page === "saved" && <Saved />}
        {page === "compare" && <Compare />}
        {page === "search" && <Search language={language} />}
        {page === "history" && <History />}
        {page === "settings" && <Settings user={user} onLogout={logout} />}
        {/* kept mounted so the conversation survives page changes */}
        <div hidden={page !== "assistant"}><Assistant language={language} user={user} onSaved={onSaved} /></div>
        {page === "admin" && <Admin />}
        <footer>This helps you prepare. Confirm every condition on the official portal before applying.</footer>
      </main>
    </div>
  );
}

createRoot(document.getElementById("root")).render(<App />);
