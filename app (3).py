"""AI Resume Assistant — Streamlit + Groq."""
import json
import os

import streamlit as st
from groq import Groq
from pypdf import PdfReader

# ---------- Page setup ----------
st.set_page_config(page_title="AI Resume Assistant", page_icon="📄", layout="wide")

MODELS = {
    "Llama 3.3 70B (best quality)": "llama-3.3-70b-versatile",
    "Llama 3.1 8B (fastest)": "llama-3.1-8b-instant",
}

# ---------- Styling ----------
st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Sora:wght@400;600;800&family=Inter:wght@400;500&display=swap');

html, body, [class*="css"] { font-family: 'Inter', sans-serif; }
h1, h2, h3 { font-family: 'Sora', sans-serif !important; letter-spacing: -0.02em; }

.stApp {
  background:
    radial-gradient(900px 500px at 85% -10%, rgba(56,189,248,.18), transparent 60%),
    radial-gradient(700px 500px at -10% 10%, rgba(251,146,60,.14), transparent 60%),
    #0d1020;
  color: #e8eaf6;
}
header[data-testid="stHeader"] { background: transparent; }
section[data-testid="stSidebar"] { background: #121631; border-right: 1px solid #232850; }

.hero { padding: 1.2rem 0 .6rem; }
.hero h1 { font-size: 3rem; font-weight: 800; margin: 0; color: #fff; }
.hero p  { color: #9aa3d0; font-size: 1.1rem; margin-top: .4rem; }

.card {
  background: #151a38; border: 1px solid #262c5a; border-radius: 16px;
  padding: 1.2rem 1.4rem; margin-bottom: 1rem;
}
.card h4 { margin: 0 0 .6rem; font-family: 'Sora'; color: #fff; }
.pill {
  display: inline-block; padding: .2rem .7rem; margin: .15rem .25rem .15rem 0;
  border-radius: 999px; font-size: .85rem; border: 1px solid;
}
.pill.good { background: rgba(52,211,153,.1); border-color: #34d399; color: #6ee7b7; }
.pill.gap  { background: rgba(251,146,60,.1); border-color: #fb923c; color: #fdba74; }

.score-ring {
  width: 150px; height: 150px; border-radius: 50%; margin: 0 auto;
  display: flex; align-items: center; justify-content: center;
  font-family: 'Sora'; font-size: 2.6rem; font-weight: 800; color: #fff;
}
.score-label { text-align: center; color: #9aa3d0; margin-top: .6rem; }

.stButton > button {
  background: linear-gradient(135deg, #38bdf8, #6366f1); color: #fff; border: 0;
  border-radius: 12px; padding: .65rem 1.4rem; font-weight: 600; font-family: 'Sora';
}
.stButton > button:hover { filter: brightness(1.1); color: #fff; border: 0; }
.stTabs [data-baseweb="tab"] { font-family: 'Sora'; }
.stTextArea textarea, .stTextInput input { background: #10142c !important; color: #e8eaf6 !important; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------- Helpers ----------
def get_api_key() -> str:
    key = st.session_state.get("api_key_input", "").strip()
    if key:
        return key
    try:
        return st.secrets["GROQ_API_KEY"]
    except Exception:
        return os.environ.get("GROQ_API_KEY", "")


def ask_groq(system: str, user: str, model: str, json_mode: bool = False, temp: float = 0.4) -> str:
    client = Groq(api_key=get_api_key())
    kwargs = {"response_format": {"type": "json_object"}} if json_mode else {}
    resp = client.chat.completions.create(
        model=model,
        temperature=temp,
        messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        **kwargs,
    )
    return resp.choices[0].message.content


def read_pdf(file) -> str:
    reader = PdfReader(file)
    return "\n".join((page.extract_text() or "") for page in reader.pages).strip()


def score_color(score: int) -> str:
    if score >= 75:
        return "#34d399"
    if score >= 50:
        return "#fbbf24"
    return "#f87171"


# ---------- Sidebar ----------
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    st.text_input(
        "Groq API key", type="password", key="api_key_input",
        help="Get a free key at console.groq.com. On Streamlit Cloud, store it in Secrets instead.",
    )
    model_name = st.selectbox("Model", list(MODELS.keys()))
    model = MODELS[model_name]
    st.divider()
    st.markdown("### 📄 Your resume")
    uploaded = st.file_uploader("Upload PDF", type=["pdf"])
    pasted = st.text_area("…or paste text", height=180, placeholder="Paste your resume here")

resume_text = ""
if uploaded:
    try:
        resume_text = read_pdf(uploaded)
    except Exception as e:
        st.sidebar.error(f"Couldn't read that PDF: {e}")
if not resume_text:
    resume_text = pasted.strip()

# ---------- Hero ----------
st.markdown(
    """
<div class="hero">
  <h1>AI Resume Assistant</h1>
  <p>Score your resume, match it to a job, sharpen your bullets, and draft a cover letter.</p>
</div>
""",
    unsafe_allow_html=True,
)

if not get_api_key():
    st.info("Add your Groq API key in the sidebar to get started.")
if not resume_text:
    st.warning("Upload a PDF or paste your resume in the sidebar.")

ready = bool(get_api_key() and resume_text)
tab1, tab2, tab3, tab4 = st.tabs(["📊 Analyze", "🎯 Job match", "✍️ Rewrite bullets", "💌 Cover letter"])

# ---------- Tab 1: Analyze ----------
with tab1:
    st.markdown("#### Get an overall score and clear feedback")
    target_role = st.text_input("Target role (optional)", placeholder="e.g. Data Analyst")
    if st.button("Analyze resume", disabled=not ready):
        with st.spinner("Reading your resume…"):
            system = (
                "You are an expert recruiter and ATS specialist. Return ONLY valid JSON with keys: "
                "score (integer 0-100), summary (string, 2 sentences), strengths (array of short strings), "
                "weaknesses (array of short strings), missing_keywords (array of short strings), "
                "improvements (array of specific, actionable strings)."
            )
            try:
                raw = ask_groq(system, f"Target role: {target_role or 'general'}\n\nRESUME:\n{resume_text}", model, json_mode=True)
                st.session_state["analysis"] = json.loads(raw)
            except Exception as e:
                st.error(f"Something went wrong: {e}")

    a = st.session_state.get("analysis")
    if a:
        score = int(a.get("score", 0))
        c1, c2 = st.columns([1, 2])
        with c1:
            col = score_color(score)
            st.markdown(
                f"""<div class="card">
                <div class="score-ring" style="background:conic-gradient({col} {score*3.6}deg,#262c5a 0deg);">
                  <div style="background:#151a38;width:118px;height:118px;border-radius:50%;
                       display:flex;align-items:center;justify-content:center;">{score}</div>
                </div><div class="score-label">Resume score</div></div>""",
                unsafe_allow_html=True,
            )
        with c2:
            st.markdown(f'<div class="card"><h4>Summary</h4>{a.get("summary","")}</div>', unsafe_allow_html=True)

        c3, c4 = st.columns(2)
        with c3:
            items = "".join(f"<li>{s}</li>" for s in a.get("strengths", []))
            st.markdown(f'<div class="card"><h4>Strengths</h4><ul>{items}</ul></div>', unsafe_allow_html=True)
        with c4:
            items = "".join(f"<li>{s}</li>" for s in a.get("weaknesses", []))
            st.markdown(f'<div class="card"><h4>Weaknesses</h4><ul>{items}</ul></div>', unsafe_allow_html=True)

        pills = "".join(f'<span class="pill gap">{k}</span>' for k in a.get("missing_keywords", []))
        st.markdown(f'<div class="card"><h4>Missing keywords</h4>{pills}</div>', unsafe_allow_html=True)
        items = "".join(f"<li>{s}</li>" for s in a.get("improvements", []))
        st.markdown(f'<div class="card"><h4>What to improve</h4><ul>{items}</ul></div>', unsafe_allow_html=True)

# ---------- Tab 2: Job match ----------
with tab2:
    st.markdown("#### See how well your resume fits a job")
    jd = st.text_area("Job description", height=220, placeholder="Paste the job posting here")
    if st.button("Check match", disabled=not (ready and jd.strip())):
        with st.spinner("Comparing resume to job…"):
            system = (
                "You are an ATS and hiring-manager simulator. Return ONLY valid JSON with keys: "
                "match_score (integer 0-100), verdict (string, 1-2 sentences), matched_skills (array of strings), "
                "missing_skills (array of strings), tailoring_tips (array of specific strings)."
            )
            try:
                raw = ask_groq(system, f"JOB DESCRIPTION:\n{jd}\n\nRESUME:\n{resume_text}", model, json_mode=True)
                st.session_state["match"] = json.loads(raw)
            except Exception as e:
                st.error(f"Something went wrong: {e}")

    m = st.session_state.get("match")
    if m:
        ms = int(m.get("match_score", 0))
        st.progress(min(max(ms, 0), 100) / 100, text=f"Match score: {ms}%")
        st.markdown(f'<div class="card"><h4>Verdict</h4>{m.get("verdict","")}</div>', unsafe_allow_html=True)
        c1, c2 = st.columns(2)
        with c1:
            pills = "".join(f'<span class="pill good">{k}</span>' for k in m.get("matched_skills", []))
            st.markdown(f'<div class="card"><h4>You already have</h4>{pills}</div>', unsafe_allow_html=True)
        with c2:
            pills = "".join(f'<span class="pill gap">{k}</span>' for k in m.get("missing_skills", []))
            st.markdown(f'<div class="card"><h4>Add or emphasize</h4>{pills}</div>', unsafe_allow_html=True)
        items = "".join(f"<li>{s}</li>" for s in m.get("tailoring_tips", []))
        st.markdown(f'<div class="card"><h4>Tailoring tips</h4><ul>{items}</ul></div>', unsafe_allow_html=True)

# ---------- Tab 3: Rewrite bullets ----------
with tab3:
    st.markdown("#### Turn weak bullet points into strong ones")
    bullets = st.text_area("Bullet points to improve", height=180, placeholder="- Worked on a sales dashboard\n- Helped the team with reports")
    tone = st.radio("Style", ["Impact-driven", "Concise", "Technical"], horizontal=True)
    if st.button("Rewrite", disabled=not (get_api_key() and bullets.strip())):
        with st.spinner("Rewriting…"):
            system = (
                f"You are a resume writing coach. Rewrite each bullet in a {tone.lower()} style: start with a strong "
                "action verb, show measurable results where plausible, keep each under 25 words. Never invent specific "
                "numbers; use placeholders like [X%] when a metric is needed. Return a bullet list only."
            )
            try:
                st.session_state["bullets_out"] = ask_groq(system, bullets, model, temp=0.6)
            except Exception as e:
                st.error(f"Something went wrong: {e}")
    if st.session_state.get("bullets_out"):
        st.markdown('<div class="card"><h4>Improved bullets</h4></div>', unsafe_allow_html=True)
        st.markdown(st.session_state["bullets_out"])
        st.code(st.session_state["bullets_out"], language="markdown")

# ---------- Tab 4: Cover letter ----------
with tab4:
    st.markdown("#### Draft a cover letter from your resume")
    c1, c2 = st.columns(2)
    company = c1.text_input("Company")
    role = c2.text_input("Role")
    jd2 = st.text_area("Job description (optional)", height=150, key="jd2")
    if st.button("Write cover letter", disabled=not (ready and company and role)):
        with st.spinner("Writing…"):
            system = (
                "You are a career coach. Write a warm, confident, specific cover letter of 250-320 words. "
                "Use only facts found in the resume. No clichés, no placeholders except [Your Name]."
            )
            try:
                st.session_state["cover"] = ask_groq(
                    system, f"Company: {company}\nRole: {role}\nJob description: {jd2}\n\nRESUME:\n{resume_text}", model, temp=0.7
                )
            except Exception as e:
                st.error(f"Something went wrong: {e}")
    if st.session_state.get("cover"):
        st.markdown(f'<div class="card">{st.session_state["cover"].replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)
        st.download_button("Download as .txt", st.session_state["cover"], file_name="cover_letter.txt")
