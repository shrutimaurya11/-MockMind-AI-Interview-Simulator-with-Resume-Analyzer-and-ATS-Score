# 🤖 MockMind
### Your AI Interviewer, Always Ready

> AI-powered interview simulator + resume ATS scorer built with **Groq LLaMA3.3-70B** and **Streamlit**

---

## ✨ What MockMind Does

| Feature | Description |
|---------|-------------|
| 🎤 **Interview Simulator** | Upload any JD → AI generates role-specific questions → answer with live timer → get scored |
| 📄 **Resume Analyzer** | Upload resume + JD → ATS score out of 100 + keyword gaps + section-by-section feedback |
| ⏱️ **Live Timer** | 2-minute countdown per question — skip or submit |
| 🤖 **AI Evaluation** | Every answer scored 0–10 with strengths, improvements, and model answer |
| 📥 **PDF Report** | Download your full interview scorecard with model answers |
| 🎯 **Personalised Questions** | Upload your resume → AI references your actual projects in questions |

---

## 🚀 Quick Start

```bash
# 1. Clone the repo
git clone https://github.com/shrutimaurya11/-MockMind-AI-Interview-Simulator-with-Resume-Analyzer-and-ATS-Score.git
cd -MockMind-AI-Interview-Simulator-with-Resume-Analyzer-and-ATS-Score

# 2. Create virtual environment
python -m venv venv
venv\Scripts\activate       # Windows
# source venv/bin/activate   # Mac/Linux

# 3. Install dependencies
pip install -r requirements.txt

# 4. Set up API key
cp .env.example .env
# Edit .env and add your Groq API key

# 5. Run the app
streamlit run app.py
```

Get a **free** Groq API key at [console.groq.com](https://console.groq.com)

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|-----------|
| LLM | Groq LLaMA3.3-70B Versatile (free API) |
| UI | Streamlit |
| PDF parsing | pypdf |
| PDF export | fpdf2 |
| Env management | python-dotenv |

---

## 🧠 How It Works

```
Interview Simulator:
  Upload JD (PDF or text)
    → LLM parses role, skills, domain
    → Generates 4–12 questions (Technical + Behavioural + HR)
    → You answer each with 2-min timer
    → LLM evaluates: score, strengths, gaps, model answer
    → Final report with readiness verdict + PDF download

Resume Analyzer:
  Upload Resume PDF + JD
    → LLM calculates ATS score (0–100)
    → Shows matched vs missing keywords
    → Scores each section: Skills, Projects, Experience, Summary
    → Gives specific improvement tips
```

---

## 📁 Project Structure

```
mockmind/
├── app.py                    # Streamlit UI — Interview + Resume Analyzer
├── interview_core.py         # AI logic — parse, generate, evaluate, report
├── requirements.txt          # Dependencies
├── .env.example              # API key template
├── .gitignore                # Excludes .env and venv
└── .streamlit/
    └── config.toml           # Blue theme configuration
```

---

## 🔑 Environment Variables

```env
GROQ_API_KEY=your_groq_api_key_here
```

---

## 💡 Key Design Decisions

- **`temperature=0` for evaluation** — consistent, fair scoring every time
- **`temperature=0.4` for question generation** — varied questions each session
- **JSON-structured LLM outputs** — every AI response parsed as structured JSON
- **JS countdown timer** — runs client-side, zero Python reruns, no button conflicts
- **Session state pattern** — all UI state persisted across Streamlit reruns

---

## 👩‍💻 Built By

**Shruti Maurya** — Built for Cognizant ACE Team Campus Hiring 2026
