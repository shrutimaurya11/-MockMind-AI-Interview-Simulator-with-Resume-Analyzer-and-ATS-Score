# =============================================================================
# app.py — Interview Simulator UI
# =============================================================================
# Flow:
#   Page 1 (Setup):    Paste JD + optional Resume → AI parses → user clicks Start
#   Page 2 (Interview): One question at a time + timer → user types → AI evaluates
#   Page 3 (Report):   Final score, strengths, gaps, readiness verdict + PDF download
# =============================================================================

import time
import streamlit as st
from fpdf import FPDF
import json
from interview_core import (
    parse_job_description,
    generate_questions,
    evaluate_answer,
    generate_final_report,
    extract_resume_text,
    call_groq
)

# =============================================================================
# PAGE CONFIG
# =============================================================================
st.set_page_config(
    page_title="MockMind",
    page_icon="🤖",
    layout="centered"
)

# =============================================================================
# SESSION STATE INITIALISATION
# =============================================================================
def init_state():
    defaults = {
        "page": "setup",
        "jd_info": None,
        "questions": [],
        "current_q": 0,
        "qa_history": [],
        "evaluating": False,
        "resume_text": "",
        "jd_parsed": False,
        "ats_result": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val

init_state()

# ── Global theme CSS ──────────────────────────────────────────────────────
st.markdown("""
<style>
/* Main background */
.stApp { background-color: #0a0f1e; }
/* Buttons — primary */
.stButton > button[kind="primary"] {
    background: linear-gradient(135deg, #1e40af, #4f8ef7) !important;
    color: white !important; border: none !important;
    font-weight: 700 !important;
}
/* Buttons — secondary */
.stButton > button:not([kind="primary"]) {
    background: transparent !important;
    border: 1px solid #4f8ef7 !important;
    color: #4f8ef7 !important;
}
/* Tabs */
.stTabs [data-baseweb="tab"] {
    color: #93c5fd !important;
    font-weight: 600 !important;
}
.stTabs [aria-selected="true"] {
    color: #ffffff !important;
    border-bottom: 2px solid #4f8ef7 !important;
}
/* Text area */
.stTextArea textarea {
    background: #0f172a !important;
    border: 1px solid #1e3a6e !important;
    color: #e2e8f0 !important;
}
/* Info boxes */
.stAlert { background: #0f172a !important; border-left: 3px solid #4f8ef7 !important; }
/* Expanders */
.streamlit-expanderHeader { color: #93c5fd !important; }
/* Divider */
hr { border-color: #1e3a6e !important; }
</style>
""", unsafe_allow_html=True)

# =============================================================================
# HELPERS
# =============================================================================
def score_to_color(score):
    if score >= 8: return "#ffffff"
    if score >= 6: return "#93c5fd"
    return "#4f8ef7"

def generate_pdf_report(report, qa_history, jd_info):
    """Generate a PDF report and return as bytes."""

    def clean(text):
        if not text: return ""
        return (str(text)
            .replace("—", "-").replace("–", "-")
            .replace("’", "'").replace("‘", "'")
            .replace("“", '"').replace("”", '"')
            .replace("•", "*").replace("…", "...")
            .encode("ascii", "ignore").decode("ascii")
        )

    def write(pdf, text, bold=False, size=11, gap=6):
        """Safe multi_cell write — handles empty strings."""
        text = clean(text).strip()
        if not text:
            return
        pdf.set_font("Arial", "B" if bold else "", size)
        pdf.multi_cell(W, gap, text)
        pdf.ln(1)

    pdf = FPDF()
    pdf.set_margins(15, 15, 15)
    pdf.add_page()
    W = pdf.w - pdf.l_margin - pdf.r_margin  # usable width

    write(pdf, f"Interview Report - {jd_info.get('role_title', 'Role')}", bold=True, size=16, gap=10)
    write(pdf, f"Company: {jd_info.get('company', 'N/A')}", size=11)
    write(pdf, f"Overall Score: {report.get('overall_score', 0)}/10 - {report.get('overall_label', '')}", size=12, bold=True)
    write(pdf, f"Readiness: {report.get('readiness', '')}", size=12)
    pdf.ln(3)

    strengths = report.get("top_strengths") or []
    if strengths:
        write(pdf, "Top Strengths:", bold=True, size=12)
        for s in strengths:
            write(pdf, f"  * {s}", size=11)
        pdf.ln(2)

    gaps = report.get("top_gaps") or []
    if gaps:
        write(pdf, "Top Gaps:", bold=True, size=12)
        for g in gaps:
            write(pdf, f"  * {g}", size=11)
        pdf.ln(2)

    tip = report.get("top_tip", "")
    if tip:
        write(pdf, "Top Tip:", bold=True, size=12)
        write(pdf, tip, size=11)
    pdf.ln(4)

    write(pdf, "Question-by-Question Breakdown:", bold=True, size=13, gap=8)
    for i, qa in enumerate(qa_history):
        write(pdf, f"Q{i+1} [{qa.get('type','')}] | Score: {qa.get('score', 0)}/10", bold=True, size=11)
        write(pdf, f"Question: {qa.get('question', '')}", size=10)
        ans = qa.get("answer", "")[:400]
        write(pdf, f"Your Answer: {ans}", size=10)
        fb  = qa.get("feedback", {})
        verdict = fb.get("one_line_verdict", "")
        if verdict:
            write(pdf, f"Verdict: {verdict}", size=10)
        model_ans = fb.get("model_answer", "")
        if model_ans:
            write(pdf, f"Model Answer: {model_ans[:400]}", size=10)
        pdf.ln(3)

    return bytes(pdf.output())

# =============================================================================
# PAGE 1: SETUP
# =============================================================================
def page_setup():
    st.markdown(
        "<h1 style='text-align:center;font-size:48px;font-weight:900;letter-spacing:-1px'>"
        "🤖 <span style='color:#4f8ef7'>Mock</span>Mind</h1>"
        "<p style='text-align:center;color:#888;font-size:15px;margin-top:-10px'>"
        "Your AI Interviewer, Always Ready</p>",
        unsafe_allow_html=True
    )
    st.divider()

    col1, col2, col3 = st.columns(3)
    col1.markdown("**Step 1**\n\nPaste JD below")
    col2.markdown("**Step 2**\n\nAI generates questions")
    col3.markdown("**Step 3**\n\nAnswer & get feedback")
    st.divider()

    # JD Input — Text OR PDF upload
    st.markdown("### 📋 Job Description")

    jd_tab1, jd_tab2 = st.tabs(["📄 Upload PDF", "✏️ Paste Text"])

    jd_text = ""

    with jd_tab1:
        jd_pdf = st.file_uploader("Upload JD as PDF", type=["pdf"], label_visibility="collapsed")
        if jd_pdf:
            jd_text = extract_resume_text(jd_pdf)
            st.success(f"✅ JD PDF uploaded and extracted successfully!")
            with st.expander("👀 Preview extracted text"):
                st.text(jd_text[:800] + ("..." if len(jd_text) > 800 else ""))

    with jd_tab2:
        typed_jd = st.text_area(
            label="Job Description",
            placeholder="Paste the full job description here...",
            height=240,
            label_visibility="collapsed"
        )
        if typed_jd.strip():
            jd_text = typed_jd

    # ── IMPROVEMENT: Resume Upload ─────────────────────────────────────────
    st.markdown("### 📄 Upload Resume (Optional)")
    st.caption("Upload your resume PDF to get personalised questions based on your actual experience")
    resume_file = st.file_uploader("Resume PDF", type=["pdf"], label_visibility="collapsed")
    if resume_file:
        resume_text = extract_resume_text(resume_file)
        st.session_state["resume_text"] = resume_text
        st.success(f"✅ Resume uploaded — AI will personalise questions from your experience")
    # ──────────────────────────────────────────────────────────────────────

    num_q = st.slider("Number of questions", min_value=4, max_value=12, value=8, step=2)

    col_a, col_b = st.columns([2, 1])
    with col_a:
        start_btn = st.button("🚀 Generate Questions & Start", use_container_width=True, type="primary")
    with col_b:
        if st.button("💡 Load Example JD", use_container_width=True):
            st.session_state["example_jd"] = True
            st.rerun()

    if st.session_state.get("example_jd"):
        jd_text = """Role: Data Analyst — Cognizant Technology Solutions
Location: Mumbai | Experience: 0-2 years (Fresher welcome)
Responsibilities:
- Analyse large datasets to extract business insights
- Build dashboards and reports using Power BI / Tableau
- Write SQL queries to pull data from relational databases
- Work with Python (Pandas, NumPy) for data cleaning and analysis
- Collaborate with business stakeholders to define KPIs
Required Skills:
- Strong SQL (JOINs, subqueries, window functions)
- Python for data analysis (Pandas, Matplotlib)
- Data visualisation tools (Power BI or Tableau)
- Excel — pivot tables, VLOOKUP, dashboards
- Good communication and presentation skills
- Basic understanding of statistics
Good to have: Machine learning basics, exposure to cloud (AWS/Azure)"""
        st.session_state["example_jd"] = False
        st.rerun()

    if start_btn:
        if not jd_text.strip() or len(jd_text.strip()) < 50:
            st.error("Please paste a proper job description (at least a few lines).")
            return
        with st.spinner("🔍 Parsing job description..."):
            jd_info = parse_job_description(jd_text)
        st.session_state["jd_info"] = jd_info
        st.session_state["jd_parsed"] = True
        st.rerun()  # rerun so the detected role section renders cleanly below

    # ── Show detected role + Start button (persists across reruns via session_state) ──
    if st.session_state.get("jd_parsed") and st.session_state.get("jd_info"):
        jd_info = st.session_state["jd_info"]
        st.markdown("### ✅ Detected Role")
        st.markdown(f"**{jd_info.get('role_title')}** @ {jd_info.get('company')}")
        st.markdown(f"Level: `{jd_info.get('experience_level')}` | Domain: `{jd_info.get('domain')}`")
        st.markdown("**Key skills:** " + " · ".join(jd_info.get("key_skills", [])))
        st.divider()

        if st.button("▶️ Start Interview", type="primary"):
            with st.spinner("⚡ Generating questions..."):
                questions = generate_questions(
                    jd_info, num_q,
                    resume_text=st.session_state.get("resume_text", "")
                )
            st.session_state["questions"] = questions
            st.session_state["page"] = "interview"
            st.session_state["jd_parsed"] = False
            st.rerun()

# =============================================================================
# PAGE 2: INTERVIEW  (with timer)
# =============================================================================
def page_interview():
    questions = st.session_state["questions"]
    idx = st.session_state["current_q"]
    total = len(questions)

    if idx >= total:
        st.session_state["page"] = "report"
        st.rerun()
        return

    q = questions[idx]
    already_answered = st.session_state.get(f"eval_done_{idx}") is not None

    # ── Timer setup ────────────────────────────────────────────────────────
    TIME_LIMIT = 120
    if "q_start_time" not in st.session_state or st.session_state.get("q_timer_idx") != idx:
        st.session_state["q_start_time"] = time.time()
        st.session_state["q_timer_idx"] = idx

    elapsed = int(time.time() - st.session_state["q_start_time"])
    remaining_at_load = max(0, TIME_LIMIT - elapsed)

    # Progress bar
    st.progress(idx / total, text=f"Question {idx + 1} of {total}")

    # ── JavaScript timer — runs in browser, ZERO reruns, no button conflicts
    if not already_answered:
        import streamlit.components.v1 as components
        timer_html = f"""
        <div id="timer-box" style="font-family:monospace;font-size:13px;color:#ffffff;margin-bottom:4px">
            ⏱️ <span id="t">2:00</span> remaining
        </div>
        <script>
        let r = {remaining_at_load};
        const el = document.getElementById("t");
        const box = document.getElementById("timer-box");
        function tick() {{
            if (r < 0) r = 0;
            const m = Math.floor(r/60), s = r%60;
            el.textContent = m+":"+String(s).padStart(2,"0");
            box.style.color = r<30 ? "#4f8ef7" : r<60 ? "#93c5fd" : "#ffffff";
            if (r > 0) {{ r--; setTimeout(tick, 1000); }}
        }}
        tick();
        </script>
        """
        components.html(timer_html, height=32)

    # ── Question display ───────────────────────────────────────────────────
    type_colors = {"Technical": "#4f8ef7", "Behavioural": "#93c5fd", "HR": "#ffffff"}
    diff_colors  = {"Easy": "#ffffff", "Medium": "#93c5fd", "Hard": "#4f8ef7"}
    t_color = type_colors.get(q.get("type"), "#4f8ef7")
    d_color = diff_colors.get(q.get("difficulty"), "#93c5fd")
    st.markdown(
        f"<span style='background:rgba(79,142,247,.1);border:1px solid {t_color};color:{t_color};"
        f"border-radius:20px;padding:2px 10px;font-size:11px;font-weight:700'>{q.get('type')}</span> "
        f"<span style='background:rgba(79,142,247,.1);border:1px solid {d_color};color:{d_color};"
        f"border-radius:20px;padding:2px 10px;font-size:11px;font-weight:700'>● {q.get('difficulty')}</span>",
        unsafe_allow_html=True
    )
    st.markdown(f"### Q{idx+1}. {q['question']}")
    st.caption(f"💡 Interviewer wants: *{q.get('what_interviewer_wants', '')}*")
    st.divider()

    # ── Answer input + Submit ──────────────────────────────────────────────
    if not already_answered:
        answer = st.text_area("Your answer:", height=160, key=f"answer_{idx}",
                              placeholder="Type your answer here...")

        col_submit, col_skip = st.columns([3, 1])

        with col_submit:
            if st.button("✅ Submit Answer", type="primary", use_container_width=True):
                if not answer.strip():
                    st.warning("Please write an answer before submitting.")
                    return
                with st.spinner("⚡ Evaluating your answer..."):
                    eval_result = evaluate_answer(q["question"], q["type"], answer, st.session_state["jd_info"])
                st.session_state["qa_history"].append({
                    "question": q["question"], "type": q["type"],
                    "answer": answer, "score": eval_result["score"], "feedback": eval_result
                })
                st.session_state[f"eval_done_{idx}"] = eval_result
                st.rerun()

        with col_skip:
            if st.button("⏭️ Skip", use_container_width=True, help="Skip this question — scores 0/10"):
                eval_result = {
                    "score": 0, "score_label": "Poor", "strengths": [],
                    "improvements": ["Question was skipped or time ran out."],
                    "model_answer": "No answer was provided for this question.",
                    "one_line_verdict": "Skipped — no answer submitted."
                }
                st.session_state["qa_history"].append({
                    "question": q["question"], "type": q["type"],
                    "answer": "[Skipped]", "score": 0, "feedback": eval_result
                })
                st.session_state[f"eval_done_{idx}"] = eval_result
                st.session_state["current_q"] += 1
                st.rerun()

    # ── Show result after submit ───────────────────────────────────────────
    if already_answered:
        eval_result = st.session_state[f"eval_done_{idx}"]
        score = eval_result["score"]
        color = score_to_color(score)
        st.markdown(
            f"**Score: <span style='color:{color}'>{score}/10 — {eval_result['score_label']}</span>**",
            unsafe_allow_html=True
        )
        st.markdown(f"*{eval_result['one_line_verdict']}*")
        st.divider()
        if eval_result.get("strengths"):
            with st.expander("✅ Strengths"):
                for s in eval_result["strengths"]:
                    st.markdown(f"- {s}")
        if eval_result.get("improvements"):
            with st.expander("🔧 What to Improve"):
                for i in eval_result["improvements"]:
                    st.markdown(f"- {i}")
        if eval_result.get("model_answer"):
            with st.expander("💡 Model Answer (ideal response)"):
                st.markdown(eval_result["model_answer"])
        st.divider()
        if idx + 1 < total:
            if st.button("Next Question →", type="primary"):
                st.session_state["current_q"] += 1
                st.rerun()
        else:
            if st.button("📊 See Final Report →", type="primary"):
                st.session_state["page"] = "report"
                st.rerun()


# =============================================================================
# PAGE 3: REPORT  (with PDF download)
# =============================================================================
def page_report():
    st.markdown("# 📊 Your Interview Report")
    qa = st.session_state["qa_history"]
    jd_info = st.session_state["jd_info"]

    if not qa:
        st.warning("No answers found. Please complete the interview first.")
        return

    with st.spinner("Generating your final report..."):
        report = generate_final_report(jd_info, qa)

    # Overall score
    score = report.get("overall_score", 0)
    color = score_to_color(score)
    st.markdown(
        f"## Overall Score: <span style='color:{color}'>{score}/10 — {report.get('overall_label', '')}</span>",
        unsafe_allow_html=True
    )
    readiness = report.get("readiness", "")
    readiness_color = "#ffffff" if "Ready" in readiness and "Almost" not in readiness else "#93c5fd" if "Almost" in readiness else "#4f8ef7"
    st.markdown(
        f"### Readiness: <span style='color:{readiness_color}'>{readiness}</span>",
        unsafe_allow_html=True
    )
    st.markdown(f"💬 *{report.get('encouragement', '')}*")
    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("**✅ Top Strengths**")
        for s in report.get("top_strengths", []):
            st.markdown(f"- {s}")
    with col2:
        st.markdown("**🔧 Top Gaps**")
        for g in report.get("top_gaps", []):
            st.markdown(f"- {g}")

    st.info(f"🎯 **Top Tip:** {report.get('top_tip', '')}")
    st.divider()

    # ── IMPROVEMENT: PDF Download ──────────────────────────────────────────
    pdf_bytes = generate_pdf_report(report, qa, jd_info)
    st.download_button(
        label="📥 Download Report as PDF",
        data=pdf_bytes,
        file_name="interview_report.pdf",
        mime="application/pdf",
        use_container_width=True
    )
    # ──────────────────────────────────────────────────────────────────────

    st.divider()
    st.markdown("### Question-by-Question Breakdown")
    for i, qa_item in enumerate(qa):
        s = qa_item["score"]
        color = score_to_color(s)
        label = qa_item["feedback"].get("score_label", "")
        with st.expander(f"Q{i+1} [{qa_item['type']}]: {qa_item['question'][:70]}... — {s}/10 {label}"):
            st.markdown(f"**Your answer:** {qa_item['answer']}")
            st.divider()
            fb = qa_item["feedback"]
            col_a, col_b = st.columns(2)
            with col_a:
                if fb.get("strengths"):
                    st.markdown("**✅ Strengths**")
                    for s_item in fb["strengths"]:
                        st.markdown(f"- {s_item}")
            with col_b:
                if fb.get("improvements"):
                    st.markdown("**🔧 Improvements**")
                    for imp in fb["improvements"]:
                        st.markdown(f"- {imp}")
            if fb.get("model_answer"):
                st.markdown("**💡 Model Answer / Sample Answer:**")
                st.info(fb["model_answer"])

    st.divider()
    if st.button("🔁 Start New Interview", use_container_width=True):
        for key in ["page","jd_info","questions","current_q","qa_history",
                    "evaluating","resume_text","q_start_time","q_timer_idx"]:
            if key in st.session_state:
                del st.session_state[key]
        init_state()
        st.rerun()

# =============================================================================
# PAGE 4: RESUME ANALYZER
# =============================================================================
def page_resume():
    st.markdown(
        "<h1 style='text-align:center;font-size:48px;font-weight:900;letter-spacing:-1px'>"
        "🤖 <span style='color:#4f8ef7'>Mock</span>Mind</h1>"
        "<p style='text-align:center;color:#888;font-size:15px;margin-top:-10px'>"
        "Resume Analyzer & ATS Score</p>",
        unsafe_allow_html=True
    )
    st.markdown("*Upload your resume + JD → get ATS score, keyword gaps, and improvement tips*")
    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        st.markdown("### 📋 Upload Resume PDF")
        resume_file = st.file_uploader("Resume", type=["pdf"], key="ats_resume", label_visibility="collapsed")
    with col2:
        st.markdown("### 📝 Job Description")
        jd_tabs = st.tabs(["📄 Upload PDF", "✏️ Paste Text"])
        ats_jd_text = ""
        with jd_tabs[0]:
            jd_pdf = st.file_uploader("JD PDF", type=["pdf"], key="ats_jd_pdf", label_visibility="collapsed")
            if jd_pdf:
                ats_jd_text = extract_resume_text(jd_pdf)
                st.success("✅ JD PDF loaded")
        with jd_tabs[1]:
            typed = st.text_area("Paste JD", height=150, key="ats_jd_text", label_visibility="collapsed")
            if typed.strip():
                ats_jd_text = typed

    st.divider()

    if st.button("🔍 Analyze Resume", type="primary", use_container_width=True):
        if not resume_file:
            st.error("Please upload your resume PDF.")
            return
        if not ats_jd_text.strip():
            st.error("Please provide a job description.")
            return

        resume_text = extract_resume_text(resume_file)
        if not resume_text.strip():
            st.error("Could not extract text from resume. Make sure it is not a scanned image PDF.")
            return

        with st.spinner("🤖 Analyzing your resume against the JD..."):
            system = """You are an expert ATS (Applicant Tracking System) and career coach.
Analyze the resume against the job description and return ONLY valid JSON. No markdown, no explanation."""

            user = f"""Analyze this resume against the job description.

JOB DESCRIPTION:
{ats_jd_text[:2000]}

RESUME:
{resume_text[:2500]}

Return this exact JSON:
{{
  "ats_score": <0-100 integer>,
  "score_label": "Weak Match / Average Match / Strong Match / Excellent Match",
  "matched_keywords": ["keyword1", "keyword2"],
  "missing_keywords": ["keyword1", "keyword2"],
  "section_scores": {{
    "skills": {{"score": <0-10>, "comment": "one line feedback"}},
    "projects": {{"score": <0-10>, "comment": "one line feedback"}},
    "experience": {{"score": <0-10>, "comment": "one line feedback"}},
    "summary": {{"score": <0-10>, "comment": "one line feedback"}}
  }},
  "strengths": ["specific strength 1", "specific strength 2", "specific strength 3"],
  "improvements": ["specific improvement 1", "specific improvement 2", "specific improvement 3"],
  "verdict": "One punchy sentence on overall fit for this role"
}}"""

            response = call_groq(system, user, temperature=0)
            try:
                start = response.find("{"); end = response.rfind("}") + 1
                result = json.loads(response[start:end])
            except Exception:
                st.error("Could not parse analysis. Please try again.")
                return

        st.session_state["ats_result"] = result

    # ── Show results ──────────────────────────────────────────────────────
    if st.session_state.get("ats_result"):
        r = st.session_state["ats_result"]
        ats = r.get("ats_score", 0)
        label = r.get("score_label", "")

        # ATS Score gauge
        ats_color = "#ffffff" if ats >= 70 else "#93c5fd" if ats >= 45 else "#4f8ef7"
        st.markdown(
            f"<h2 style='text-align:center'>ATS Score: "
            f"<span style='color:{ats_color}'>{ats}/100 — {label}</span></h2>",
            unsafe_allow_html=True
        )
        st.progress(ats / 100)
        st.markdown(f"<p style='text-align:center;font-style:italic'>{r.get('verdict', '')}</p>",
                    unsafe_allow_html=True)
        st.divider()

        # Keyword match
        col_a, col_b = st.columns(2)
        with col_a:
            matched = r.get("matched_keywords", [])
            st.markdown(f"**✅ Matched Keywords ({len(matched)})**")
            if matched:
                st.markdown(" ".join([f"`{k}`" for k in matched]))
            else:
                st.caption("None found")
        with col_b:
            missing = r.get("missing_keywords", [])
            st.markdown(f"**❌ Missing Keywords ({len(missing)})**")
            if missing:
                st.markdown(" ".join([f"`{k}`" for k in missing]))
            else:
                st.caption("None — great coverage!")
        st.divider()

        # Section scores
        st.markdown("### 📊 Section-by-Section Score")
        sections = r.get("section_scores", {})
        sec_cols = st.columns(4)
        sec_names = ["skills", "projects", "experience", "summary"]
        sec_icons = ["🛠️", "🚀", "💼", "📝"]
        for i, (sec, icon) in enumerate(zip(sec_names, sec_icons)):
            data = sections.get(sec, {})
            score = data.get("score", 0)
            comment = data.get("comment", "")
            color = "#ffffff" if score >= 8 else "#93c5fd" if score >= 5 else "#4f8ef7"
            with sec_cols[i]:
                st.markdown(
                    f"<div style='text-align:center;padding:10px;border:1px solid {color};"
                    f"border-radius:8px'>{icon}<br><b>{sec.title()}</b><br>"
                    f"<span style='color:{color};font-size:20px'><b>{score}/10</b></span><br>"
                    f"<small>{comment}</small></div>",
                    unsafe_allow_html=True
                )
        st.divider()

        # Strengths & improvements
        col_s, col_i = st.columns(2)
        with col_s:
            st.markdown("**✅ Resume Strengths**")
            for s in r.get("strengths", []):
                st.markdown(f"- {s}")
        with col_i:
            st.markdown("**🔧 What to Improve**")
            for imp in r.get("improvements", []):
                st.markdown(f"- {imp}")

        st.divider()
        if st.button("🔁 Analyze Another Resume", use_container_width=True):
            st.session_state["ats_result"] = None
            st.rerun()


# =============================================================================
# ROUTER
# =============================================================================

# Top navigation tabs — always visible on the page
tab_sim, tab_ats = st.tabs(["🎤 Interview", "📄 Resume Analyzer"])

with tab_sim:
    page = st.session_state.get("page", "setup")
    if page == "setup":
        page_setup()
    elif page == "interview":
        page_interview()
    elif page == "report":
        page_report()

with tab_ats:
    page_resume()
