# 🎯 AI Interview Simulator
### Groq LLaMA3.3-70B · Streamlit · Role-Specific · Real-Time Feedback

An AI-powered interview simulator that generates **role-specific questions** from any job description and evaluates your answers with **detailed, actionable feedback** — just like a real interviewer would.

---

## ✨ What It Does

1. **Paste any job description** → AI extracts the role, skills, domain, experience level
2. **Upload your resume (optional)** → AI personalises questions from your actual projects
3. **Generates 4–12 questions** across Technical, Behavioural, and HR categories
4. **You answer each question** in a live chat-like interface with a 2-minute timer
5. **AI evaluates every answer** → score out of 10, strengths, gaps, model answer
6. **Final report** → overall score, readiness verdict, top tips + download as PDF

---

## 🛠️ Tech Stack

| Component | Technology |
|-----------|-----------|
| LLM | Groq LLaMA3.3-70B Versatile (free API) |
| UI | Streamlit |
| JD Parsing | LLM → structured JSON extraction |
| Question Gen | Role-aware prompt + optional resume personalisation |
| Evaluation | temp=0 → consistent, fair scoring |
| Final Report | Aggregated analysis across all Q&A pairs |
| PDF Export | fpdf2 |

---

## 🚀 Setup

```bash
git clone https://github.com/yourusername/interview-simulator
cd interview-simulator

python -m venv venv
venv\Scripts\activate      # Windows
# source venv/bin/activate  # Mac/Linux

pip install -r requirements.txt

# Create .env file:
echo "GROQ_API_KEY=your_key_here" > .env

streamlit run app.py
```

Get a free Groq API key at **console.groq.com**

---

## 🧠 Key Design Decisions

- **temperature=0 for evaluation** — consistent, fair scoring (no randomness in judgment)
- **temperature=0.4 for question generation** — varied questions each session
- **JSON-structured LLM outputs** — every AI response is parsed as JSON for clean UI rendering
- **Resume upload** — personalises questions from candidate's own projects and skills
- **Timer per question** — simulates real interview pressure (2 min per question)
- **Model answer after submit** — shows ideal answer only after candidate commits

---

## 📁 Project Structure

```
interview-simulator/
├── app.py               # Streamlit UI (Setup → Interview → Report)
├── interview_core.py    # AI logic (parse, generate, evaluate, report, resume extract)
├── requirements.txt     # groq, streamlit, python-dotenv, pypdf, fpdf2
├── .env                 # GROQ_API_KEY (never committed)
└── .gitignore
```
