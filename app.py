"""Training documents web app: 2 application letters + certificate.  Run:  python app.py"""
import base64, io, json, os, tempfile, webbrowser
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
<button id="go">Generate PDF</button><a id="dl" hidden>Download PDF</a><button id="reset">Reset to sample data</button></aside><iframe id="view"></iframe>
<script>
const DEF = __DEFAULTS__;
const APP = [["name","Your name"],["reg","Register number"],["dept","Department"],["year","Year of study"],["college","College"],["email","Email"],["phone","Phone"],["company","Company name"],["caddr","Company address"],["domain","Training domain"],["start","Start date","date"],["end","End date","date"],["skills","Skills"],["today","Application date","date"]];
const CERT = [["org","Organization name"],["addr","Address / contact line"],["domain","Training domain"],["project","Project / topic"],["start","Start date","date"],["end","End date","date"],["remark","Performance"],["sname","Signatory"],["stitle","Designation"],["place","Place"],["idate","Issue date","date"],["students","Students: one per line (Name, Reg. No., Department, College)","area"]];
const person = {name:"Arun Kumar", reg:"123456789", dept:"Electronics and Communication Engineering", year:"Third year", college:"XYZ College of Engineering", email:"arun@example.com", phone:"90000 00000", company:"ABC Technologies Pvt. Ltd.", caddr:"No. 12, Anna Salai, Chennai - 600002", skills:"Python, C and basic electronics", today:"2026-11-15"};
const short = {domain:"Artificial Intelligence and Robotics", start:"2026-12-01", end:"2026-12-05"};
const long = {domain:"Data Science", start:"2027-05-03", end:"2027-06-02"};
const SAMPLE = {inapp:{...person, ...short}, incert:{...DEF, ...short}, itapp:{...person, ...long, today:"2027-04-05"},
  itcert:{...DEF, ...long, project:"Student Performance Prediction", idate:"2027-06-03"}};
const TABS = {inapp:"Inplant application", incert:"Inplant certificate", itapp:"Internship application", itcert:"Internship certificate"};
const isCert = () => tab.endsWith("cert");
const $ = id => document.getElementById(id);
let state = {}; try { state = JSON.parse(localStorage.getItem("docs")) || {}; } catch {}
let tab = TABS[state.tab] ? state.tab : "incert";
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
    el.oninput = () => { v[key] = el.value; if (!isCert() && !v.edited) $("letter").value = v.letter = compose(v); save(); };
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

    def do_GET(self):
        self.reply(200, "text/html; charset=utf-8", page().encode())

    def do_POST(self):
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
    hosted = "PORT" in os.environ          # set by hosting services such as Render
    port = int(os.environ.get("PORT", PORT))
    server = HTTPServer(("0.0.0.0" if hosted else "127.0.0.1", port), Handler)
    if not hosted:
        print(f"Open http://localhost:{port}  (Ctrl+C to stop)")
        webbrowser.open(f"http://localhost:{port}")
    server.serve_forever()
