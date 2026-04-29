# =============================================================================
# interview_core.py — AI Brain for the Interview Simulator
# =============================================================================
import os, json
from dotenv import load_dotenv
from groq import Groq
from pypdf import PdfReader

load_dotenv()
client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL = "llama-3.3-70b-versatile"

# =============================================================================
# HELPER: call_groq()
# =============================================================================
def call_groq(system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
    """Sends a message to Groq LLaMA3.3 70B. Returns response text."""
    response = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt}
        ],
        temperature=temperature,
        max_tokens=2000
    )
    return response.choices[0].message.content

# =============================================================================
# NEW: extract_resume_text()  ← IMPROVEMENT ADDED
# =============================================================================
def extract_resume_text(pdf_file) -> str:
    """Extract text from an uploaded resume PDF (Streamlit UploadedFile)."""
    try:
        reader = PdfReader(pdf_file)
        text = ""
        for page in reader.pages:
            text += page.extract_text() or ""
        return text[:3000]  # limit to 3000 chars to stay within token budget
    except Exception:
        return ""

# =============================================================================
# FUNCTION 1: parse_job_description()
# =============================================================================
def parse_job_description(jd_text: str) -> dict:
    """Parses a job description and returns a structured summary dict."""
    system = """You are an expert HR analyst.
Extract key information from the job description and return ONLY valid JSON.
No explanation, no markdown, no code blocks. Just the raw JSON object."""

    user = f"""Extract the following from this job description and return as JSON:
{{
  "role_title": "exact job title",
  "company": "company name or Not specified",
  "experience_level": "Fresher / Junior / Mid-level / Senior",
  "key_skills": ["skill1", "skill2", "skill3", "skill4", "skill5"],
  "key_responsibilities": ["responsibility1", "responsibility2", "responsibility3"],
  "domain": "e.g. Software Engineering / Data Science / Finance / Marketing etc."
}}

Job Description:
{jd_text}"""

    response = call_groq(system, user, temperature=0)
    try:
        start = response.find("{"); end = response.rfind("}") + 1
        return json.loads(response[start:end])
    except (json.JSONDecodeError, ValueError):
        return {
            "role_title": "the role", "company": "Not specified",
            "experience_level": "Fresher",
            "key_skills": ["communication", "problem solving", "teamwork"],
            "key_responsibilities": ["as described in the JD"],
            "domain": "General"
        }

# =============================================================================
# FUNCTION 2: generate_questions()  ← RESUME SUPPORT ADDED
# =============================================================================
def generate_questions(jd_info: dict, num_questions: int = 8, resume_text: str = "") -> list:
    """
    Generates role-specific interview questions based on parsed JD.
    If resume_text is provided, 2-3 questions will reference the candidate's own experience.
    """
    tech_count = max(2, num_questions // 3)
    beh_count  = max(2, num_questions // 3)
    hr_count   = num_questions - tech_count - beh_count

    resume_section = ""
    if resume_text.strip():
        resume_section = f"""
Candidate Resume (use this to personalise 2-3 questions — reference their actual projects/skills):
{resume_text}
"""

    system = """You are a senior interviewer at a top company.
Generate realistic, role-specific interview questions.
Return ONLY valid JSON array. No markdown, no explanation, no code blocks."""

    user = f"""Generate {num_questions} interview questions for this role:

Role: {jd_info.get('role_title', 'the role')}
Domain: {jd_info.get('domain', 'General')}
Experience Level: {jd_info.get('experience_level', 'Fresher')}
Key Skills: {', '.join(jd_info.get('key_skills', []))}
Key Responsibilities: {', '.join(jd_info.get('key_responsibilities', []))}
{resume_section}
Mix: {tech_count} Technical, {beh_count} Behavioural, {hr_count} HR

Return as JSON array:
[{{
  "id": 1,
  "question": "...",
  "type": "Technical",
  "difficulty": "Medium",
  "what_interviewer_wants": "one sentence hint about ideal answer focus"
}}]"""

    response = call_groq(system, user, temperature=0.4)
    try:
        start = response.find("["); end = response.rfind("]") + 1
        questions = json.loads(response[start:end])
        for i, q in enumerate(questions):
            q["id"] = i + 1
        return questions
    except (json.JSONDecodeError, ValueError):
        return [
            {"id":1,"question":"Tell me about yourself.","type":"HR",
             "difficulty":"Easy","what_interviewer_wants":"Concise, relevant background summary"},
            {"id":2,"question":f"Why do you want this {jd_info.get('role_title','role')}?","type":"HR",
             "difficulty":"Easy","what_interviewer_wants":"Genuine motivation and research"},
            {"id":3,"question":"Describe a challenging project you worked on.","type":"Behavioural",
             "difficulty":"Medium","what_interviewer_wants":"STAR format: Situation, Task, Action, Result"}
        ]

# =============================================================================
# FUNCTION 3: evaluate_answer()
# =============================================================================
def evaluate_answer(question: str, q_type: str, user_answer: str, jd_info: dict) -> dict:
    """
    Evaluates a candidate's answer. Returns score, strengths, gaps, model answer.
    temperature=0 — consistent, fair scoring every time.
    """
    system = """You are a strict but fair senior interviewer.
Evaluate the candidate's answer honestly and constructively.
Return ONLY valid JSON. No markdown, no explanation, no code blocks."""

    user = f"""Evaluate this interview answer:

Role: {jd_info.get('role_title', 'the role')}
Question Type: {q_type}
Question: {question}
Candidate's Answer: {user_answer}

Return JSON:
{{
  "score": <1-10>,
  "score_label": "Poor/Fair/Good/Excellent",
  "strengths": ["specific thing they did well"],
  "improvements": ["specific gap or missing element"],
  "model_answer": "A 3-5 sentence example of an ideal answer",
  "one_line_verdict": "One punchy sentence summarising the answer quality"
}}"""

    response = call_groq(system, user, temperature=0)
    try:
        start = response.find("{"); end = response.rfind("}") + 1
        result = json.loads(response[start:end])
        result["score"] = max(1, min(10, int(result.get("score", 5))))
        s = result["score"]
        result["score_label"] = "Poor" if s<=4 else "Fair" if s<=6 else "Good" if s<=8 else "Excellent"
        return result
    except (json.JSONDecodeError, ValueError, KeyError):
        return {
            "score": 5, "score_label": "Fair",
            "strengths": ["Answer was submitted"],
            "improvements": ["Could not fully parse evaluation — try again"],
            "model_answer": "Please try submitting your answer again.",
            "one_line_verdict": "Evaluation parsing failed — please retry."
        }

# =============================================================================
# FUNCTION 4: generate_final_report()
# =============================================================================
def generate_final_report(jd_info: dict, qa_history: list) -> dict:
    """Generates an overall performance report after all questions are answered."""
    avg_score = sum(qa["score"] for qa in qa_history) / len(qa_history) if qa_history else 0
    summary = "\n".join([
        f"Q{i+1} [{qa['type']}]: {qa['question']}\n  Answer: {qa['answer'][:200]}\n  Score: {qa['score']}/10"
        for i, qa in enumerate(qa_history)
    ])

    system = """You are a senior HR manager giving final interview feedback.
Be honest, specific, and constructive. Return ONLY valid JSON."""

    user = f"""Generate a final interview performance report.

Role: {jd_info.get('role_title', 'the role')}
Average Score: {avg_score:.1f}/10

Interview Summary:
{summary}

Return JSON:
{{
  "overall_score": {avg_score:.1f},
  "overall_label": "Poor/Fair/Good/Excellent",
  "top_strengths": ["strength1", "strength2"],
  "top_gaps": ["gap1", "gap2"],
  "readiness": "Ready / Almost Ready / Needs Work",
  "top_tip": "The single most impactful thing to improve",
  "encouragement": "One genuine encouraging sentence"
}}"""

    response = call_groq(system, user, temperature=0)
    try:
        start = response.find("{"); end = response.rfind("}") + 1
        return json.loads(response[start:end])
    except (json.JSONDecodeError, ValueError):
        label = "Good" if avg_score >= 7 else "Fair" if avg_score >= 5 else "Poor"
        return {
            "overall_score": round(avg_score, 1), "overall_label": label,
            "top_strengths": ["Completed the full interview"],
            "top_gaps": ["Review individual question feedback above"],
            "readiness": "Almost Ready",
            "top_tip": "Practice answering out loud — clarity comes with repetition.",
            "encouragement": "You completed the simulator — that itself takes courage. Keep practising."
        }
