"""Training documents web app: 2 application letters + certificate.  Run:  python app.py"""
import base64, hashlib, hmac, io, json, os, secrets, tempfile, time, webbrowser
from http.cookies import SimpleCookie
from urllib.parse import parse_qs
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from certificate_generator import CONFIG, STUDENTS, generate

PORT = 8000
DATES = ("start", "end", "idate")

# Login details come from environment variables, so they never go into GitHub.
USER = os.environ.get("APP_USERNAME", "")
PASSWORD = os.environ.get("APP_PASSWORD", "")
HOSTED = "PORT" in os.environ
KEY = secrets.token_bytes(32)          # new on every restart, so users log in again
HOURS = 8
failures = []                          # times of recent wrong attempts

LOGIN = """<!DOCTYPE html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Log in</title><style>body{margin:0;min-height:100vh;display:grid;place-items:center;background:#dfe3ec;font-family:system-ui;color:#14284b}
form{background:#fff;padding:28px;border-radius:10px;width:280px}h2{margin:0 0 8px}p{color:#a11;font-size:14px}
label{display:block;font-size:13px;font-weight:600;margin-top:12px}input,button{box-sizing:border-box;width:100%;padding:10px;margin-top:4px;font:inherit}
button{margin-top:18px;background:#14284b;color:#fff;border:0;border-radius:6px;cursor:pointer}</style></head><body>
<form method="post" action="/login"><h2>Training documents</h2><p>__MSG__</p>
<label>Username<input name="username" required autofocus></label>
<label>Password<input name="password" type="password" required></label><button>Log in</button></form></body></html>"""


def token(expiry):
    return f"{expiry}.{hmac.new(KEY, str(expiry).encode(), hashlib.sha256).hexdigest()}"


def same(a, b):
    return hmac.compare_digest(a.encode(), b.encode())

PAGE = r"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>Training Documents</title><style>
body{margin:0;display:grid;grid-template-columns:380px 1fr;height:100vh;font-family:system-ui;color:#14284b}
aside{padding:16px;overflow:auto;background:#f4f5f8}
label{display:block;font-size:13px;font-weight:600;margin-top:10px}
input,textarea{display:block;box-sizing:border-box;width:100%;padding:8px;margin-top:4px;font:inherit;font-size:14px}
button,a{display:block;box-sizing:border-box;width:100%;margin-top:10px;padding:10px;text-align:center;background:#14284b;color:#fff;border:0;border-radius:6px;font:600 14px system-ui;text-decoration:none;cursor:pointer}
nav{display:flex;gap:6px} nav button{background:#fff;color:#14284b;border:1px solid #14284b;font-size:12px} nav button.on{background:#14284b;color:#fff}
iframe{width:100%;height:100%;border:0;background:#dfe3ec} [hidden]{display:none}</style></head><body>
<aside><nav></nav><div id="fields"></div>
<div id="letterbox"><label>Letter (you can edit it)<textarea id="letter" rows="16"></textarea></label><button id="redo">Rewrite letter from details</button></div>
<button id="go">Generate PDF</button><a id="dl" hidden>Download PDF</a><button id="reset">Reset to sample data</button><a href="/logout">Log out</a></aside><iframe id="view"></iframe>
<script>
const DEF = __DEFAULTS__;
const APP = [["name","Your name"],["reg","Register number"],["dept","Department"],["year","Year of study"],["college","College"],["email","Email"],["phone","Phone"],["company","Company name"],["caddr","Company address"],["domain","Training domain"],["start","Start date","date"],["end","End date","date"],["skills","Skills"],["today","Application date","date"]];
const CERT = [["org","Organization name"],["addr","Address / contact line"],["domain","Training domain"],["project","Project / topic"],["start","Start date","date"],["end","End date","date"],["remark","Performance"],["sname","Signatory"],["stitle","Designation"],["place","Place"],["idate","Issue date","date"],["students","Students: one per line (Name, Reg. No., Department, College)","area"],["certno","Certificate number (blank = automatic)"],["days","Number of days (blank = automatic)"],["lbl_reg","Label for register number"],["lbl_date","Label for date"],["lbl_place","Label for place"]];
const person = {name:"Arun Kumar", reg:"123456789", dept:"Electronics and Communication Engineering", year:"Third year", college:"XYZ College of Engineering", email:"arun@example.com", phone:"90000 00000", company:"ABC Technologies Pvt. Ltd.", caddr:"No. 12, Anna Salai, Chennai - 600002", skills:"Python, C and basic electronics", today:"2026-11-15"};
const short = {domain:"Artificial Intelligence and Robotics", start:"2026-12-01", end:"2026-12-05"};
const long = {domain:"Data Science", start:"2027-05-03", end:"2027-06-02"};
const SAMPLE = {inapp:{...person, ...short}, incert:{...DEF, ...short, certno:"ITC/2026/001", days:"5"}, itapp:{...person, ...long, today:"2027-04-05"},
  itcert:{...DEF, ...long, project:"Student Performance Prediction", idate:"2027-06-03", certno:"INT/2027/001", days:"31"}};
const TABS = {inapp:"Inplant application", incert:"Inplant certificate", itapp:"Internship application", itcert:"Internship certificate"};
const isCert = () => tab.endsWith("cert");
const $ = id => document.getElementById(id);
let state = {}; try { state = JSON.parse(localStorage.getItem("docs")) || {}; } catch {}
let tab = TABS[state.tab] ? state.tab : "incert";
for (const t in TABS) if (state[t]) state[t] = {...SAMPLE[t], ...state[t]};   // add newly introduced fields
if (!state.filled) {                       // fill the once-blank new boxes with samples, one time only
  for (const t of ["incert","itcert"]) if (state[t]) for (const k of ["certno","days"]) state[t][k] ||= SAMPLE[t][k];
  state.filled = true;
}
const data = () => state[tab] ||= {...SAMPLE[tab]};
const save = () => { try { localStorage.setItem("docs", JSON.stringify(state)); } catch { alert("Could not save. Try a smaller logo."); } };
const d = s => s ? s.split("-").reverse().join("/") : "________";

function compose(v) {
  const g = k => v[k] || "________";
  const kind = tab === "inapp" ? "Inplant Training" : "Internship Training";
  const why = tab === "inapp"
    ? "I am keen to understand how concepts from my course are applied in industry."
    : "I am keen to gain practical experience by contributing to real work in your team.";
  return `From\n${g("name")} (Reg. No. ${g("reg")})\n${g("year")}, ${g("dept")}\n${g("college")}\n${g("email")} | ${g("phone")}\n\nTo\nThe HR Manager\n${g("company")}\n${g("caddr")}\n\nDate: ${d(v.today)}\n\nSubject: Application for ${kind} in ${g("domain")}\n\nRespected Sir/Madam,\n\nI am ${g("name")}, a ${g("year")} student of ${g("dept")} at ${g("college")}. I request an opportunity to undergo ${kind} in ${g("domain")} at your organization from ${d(v.start)} to ${d(v.end)}. ${why}\n\nMy skills include ${g("skills")}. I assure you that I will follow the rules of your organization and complete the training sincerely.\n\nKindly consider my application.\n\nThank you.\n\nYours sincerely,\n\n\n${g("name")}`;
}

function show() {
  state.tab = tab; const v = data();
  document.querySelectorAll("nav button").forEach(b => b.className = b.dataset.t === tab ? "on" : "");
  $("fields").innerHTML = "";
  for (const [key, text, type] of (isCert() ? CERT : APP)) {
    const label = document.createElement("label"), el = document.createElement(type === "area" ? "textarea" : "input");
    label.textContent = text;
    if (type === "date") el.type = "date";
    if (type === "area") { el.rows = 5; el.wrap = "off"; }
    el.value = v[key] || "";
    el.dataset.k = key;
    el.oninput = () => { v[key] = el.value;
      if (isCert() && (key === "start" || key === "end")) {
        const n = Math.round((new Date(v.end) - new Date(v.start)) / 86400000) + 1;
        v.days = n > 0 ? String(n) : "";
        const box = document.querySelector('[data-k="days"]'); if (box) box.value = v.days;
      } if (!isCert() && !v.edited) $("letter").value = v.letter = compose(v); save(); };
    label.append(el); $("fields").append(label);
  }
  if (isCert()) {
    const label = document.createElement("label"), el = document.createElement("input");
    label.textContent = v.logo ? "Logo (saved; choose a file to replace)" : "Logo (optional)";
    el.type = "file"; el.accept = "image/png,image/jpeg";
    el.onchange = () => { const r = new FileReader(); r.onload = () => { v.logo = r.result; save(); }; r.readAsDataURL(el.files[0]); };
    label.append(el); $("fields").append(label);
  }
  $("letterbox").hidden = isCert();
  if (!isCert()) $("letter").value = v.letter || compose(v);
  $("view").src = "about:blank"; $("dl").hidden = true; save(); $("go").onclick();
}
for (const t in TABS) { const b = document.createElement("button"); b.textContent = TABS[t]; b.dataset.t = t; b.onclick = () => { tab = t; show(); }; document.querySelector("nav").append(b); }
$("letter").oninput = () => { data().letter = $("letter").value; data().edited = true; save(); };
$("redo").onclick = () => { if (!confirm("Replace your edited letter?")) return; const v = data(); v.edited = false; $("letter").value = v.letter = compose(v); save(); };
$("go").onclick = async () => {
  const t = tab;
  const body = isCert() ? {...data(), kind: t === "itcert" ? "Internship Training" : "Inplant Training"} : {letter: $("letter").value};
  const res = await fetch(isCert() ? "/pdf" : "/letter", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(body)});
  if (res.status === 401) return location.assign("/login");
  if (!res.ok) return alert(await res.text());
  const blob = await res.blob();
  if (t !== tab) return;
  const url = URL.createObjectURL(blob);
  $("view").src = url; $("dl").href = url; $("dl").download = {inapp:"inplant_application", incert:"inplant_certificate", itapp:"internship_application", itcert:"internship_certificate"}[t] + ".pdf"; $("dl").hidden = false;
};
$("reset").onclick = () => { if (confirm("Replace this tab with sample data?")) { delete state[tab]; show(); } };
show();
</script></body></html>"""


def page():
    defaults = {k: str(v) for k, v in CONFIG.items()}
    defaults["students"] = "\n".join(STUDENTS)
    return PAGE.replace("__DEFAULTS__", json.dumps(defaults).replace("<", "\\u003c"))


def certificate_pdf(data):
    cfg = {key: data.get(key, "").strip() for key in CONFIG}
    cfg["kind"] = data.get("kind", "Inplant Training")
    for key in DATES:
        cfg[key] = date.fromisoformat(cfg[key])
    if cfg["end"] < cfg["start"]:
        raise ValueError("End date is before start date")
    rows = [r for r in data.get("students", "").splitlines() if r.strip()]
    if len(rows) > 100:
        raise ValueError("Maximum 100 students at a time")
    if not rows:
        raise ValueError("Add at least one student")
    bad = [r for r in rows if len(r.split(",")) != 4]
    if bad:
        raise ValueError(f"Each line needs Name, Reg. No., Department, College. Check: {bad[0]}")
    with tempfile.TemporaryDirectory() as tmp:
        logo = None
        if data.get("logo"):
            logo = str(Path(tmp, "logo"))
            Path(logo).write_bytes(base64.b64decode(data["logo"].split(",", 1)[1]))
        out = Path(tmp, "certificate.pdf")
        generate(rows, out, logo, cfg)
        return out.read_bytes()


def letter_pdf(data):
    buf = io.BytesIO()
    style = ParagraphStyle("l", fontName="Times-Roman", fontSize=12, leading=16)
    story = [Paragraph(escape(line), style) if line.strip() else Spacer(1, 12)
             for line in data["letter"].splitlines()]
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=64, rightMargin=64,
                      topMargin=54, bottomMargin=54, title="Application").build(story)
    return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    timeout = 30

    def reply(self, code, kind, body):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def logged_in(self):
        if not PASSWORD:
            return not HOSTED          # no login locally; locked when online
        cookie = SimpleCookie(self.headers.get("Cookie", "")).get("session")
        if not cookie:
            return False
        expiry = cookie.value.split(".")[0]
        return expiry.isdigit() and int(expiry) > time.time() and same(cookie.value, token(int(expiry)))

    def redirect(self, to, cookie=None):
        self.send_response(303)
        self.send_header("Location", to)
        if cookie is not None:
            value, age = cookie
            secure = "; Secure" if HOSTED else ""
            self.send_header("Set-Cookie", f"session={value}; Max-Age={age}; Path=/; HttpOnly; SameSite=Lax{secure}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def login_page(self, code=200, message=""):
        if HOSTED and not (USER and PASSWORD):
            message = "Login is not set up. Add APP_USERNAME and APP_PASSWORD on the server."
        self.reply(code, "text/html; charset=utf-8", LOGIN.replace("__MSG__", message).encode())

    def log_in(self):
        size = int(self.headers.get("Content-Length", 0))
        if not 0 < size <= 2000:
            return self.login_page(400, "Invalid request")
        form = parse_qs(self.rfile.read(size).decode(errors="replace"))
        failures[:] = [t for t in failures if time.time() - t < 300]
        if len(failures) >= 10:
            return self.login_page(429, "Too many attempts. Wait 5 minutes.")
        user_ok = same(form.get("username", [""])[0], USER)
        password_ok = same(form.get("password", [""])[0], PASSWORD)
        if USER and PASSWORD and user_ok and password_ok:
            expiry = int(time.time()) + HOURS * 3600
            return self.redirect("/", (token(expiry), HOURS * 3600))
        failures.append(time.time())
        self.login_page(401, "Wrong username or password")

    def do_GET(self):
        if self.path == "/logout":
            return self.redirect("/login", ("", 0))
        if self.path == "/login":
            return self.login_page()
        if not self.logged_in():
            return self.redirect("/login")
        self.reply(200, "text/html; charset=utf-8", page().encode())

    def do_POST(self):
        if self.path == "/login":
            return self.log_in()
        if not self.logged_in():
            return self.reply(401, "text/plain", b"Please log in")
        try:
            make = {"/pdf": certificate_pdf, "/letter": letter_pdf}.get(self.path)
            if not make or self.headers.get("Content-Type") != "application/json":
                raise ValueError("Bad request")
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 3_000_000:
                raise ValueError("Too much data (use a smaller logo)")
            data = json.loads(self.rfile.read(size))
            self.reply(200, "application/pdf", make(data))
        except Exception as e:
            self.reply(400, "text/plain; charset=utf-8", f"Could not make the PDF: {e}".encode())


if __name__ == "__main__":
    hosted = HOSTED
    port = int(os.environ.get("PORT", PORT))
    server = HTTPServer(("0.0.0.0" if hosted else "127.0.0.1", port), Handler)
    if not hosted:
        print(f"Open http://localhost:{port}  (Ctrl+C to stop)")
        webbrowser.open(f"http://localhost:{port}")
    server.serve_forever()
