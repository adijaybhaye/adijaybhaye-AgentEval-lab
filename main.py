import os
import json
import re
from pathlib import Path

from dotenv import load_dotenv
from openai import OpenAI
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from engine.evaluator import evaluate_answer, load_dataset
from engine.pii_scrubber import scrub_pii
from engine.report_generator import generate_report
from engine.database import get_results, save_result


BASE_DIR = Path(__file__).resolve().parent
REPORT_PATH = BASE_DIR / "reports" / "evaluation_report.json"
DASHBOARD_PATH = BASE_DIR / "dashboard"

load_dotenv(BASE_DIR / ".env")


app = FastAPI(
    title="AgentEval Lab",
    description="AI Agent Evaluation and Testing Platform",
    version="3.0.0"
)


# -----------------------------
# DATABASE HELPER
# -----------------------------

def save_evaluation(question, answer, result, evaluation_type):
    try:
        if "score_percentage" not in result:
            return

        save_result({
            "question": question,
            "answer": answer,
            "score_percentage": result["score_percentage"],
            "status": evaluation_type
        })

    except Exception as error:
        print("SQL Storage Error:", error)


# -----------------------------
# API MODELS
# -----------------------------

class EvaluationRequest(BaseModel):
    question_id: str
    answer: str


class CustomEvaluationRequest(BaseModel):
    question: str
    answer: str
    expected_answer: str = ""
    marks: int = Field(default=5, gt=0, le=100)


class ReportRequest(BaseModel):
    evaluations: list[EvaluationRequest]


# -----------------------------
# GROQ API CLIENT
# -----------------------------

def get_groq_client():
    api_key = os.getenv("GROQ_API_KEY")

    if not api_key:
        raise ValueError("Groq API key not configured in .env")

    return OpenAI(
        api_key=api_key,
        base_url="https://api.groq.com/openai/v1"
    )


# -----------------------------
# AI EVALUATION ENGINE
# -----------------------------

def call_groq(question, answer, expected_answer, marks):
    client = get_groq_client()

    prompt = f"""
You are an expert educational answer evaluator.

Evaluate the student's answer fairly.

Question: {question}

Reference answer:
{expected_answer if expected_answer else "No reference answer provided. Use your subject knowledge."}

Student answer:
{answer}

Maximum marks: {marks}

Evaluate:
1. Conceptual correctness
2. Relevance
3. Completeness
4. Important missing points

Do not reward keyword matching alone.
Do not give full marks for an incomplete answer.

Return ONLY valid JSON in this format:
{{
  "score_percentage": 0,
  "feedback": "Clear feedback",
  "strengths": ["strength 1"],
  "missing_points": ["missing point 1"]
}}
"""

    response = client.chat.completions.create(
        model="openai/gpt-oss-20b",
        messages=[
            {
                "role": "system",
                "content": "You are a fair educational evaluator. Return valid JSON only."
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        temperature=0.2
    )

    content = response.choices[0].message.content or ""
    content = content.strip()

    content = re.sub(r"^```(?:json)?\s*", "", content)
    content = re.sub(r"\s*```$", "", content)

    start = content.find("{")
    end = content.rfind("}")

    if start == -1 or end == -1:
        raise ValueError("AI returned an invalid response. Please try again.")

    result = json.loads(content[start:end + 1])

    score = max(
        0,
        min(100, float(result.get("score_percentage", 0)))
    )

    return {
        "score_percentage": round(score, 2),
        "earned_marks": round(score / 100 * marks, 2),
        "total_marks": marks,
        "feedback": result.get("feedback", ""),
        "strengths": result.get("strengths", []),
        "missing_points": result.get("missing_points", [])
    }


# -----------------------------
# BASELINE CUSTOM EVALUATOR
# -----------------------------

def evaluate_custom_baseline(question, answer, expected_answer, marks):
    if not expected_answer.strip():
        return {
            "error": "Reference answer is required for Baseline Evaluation."
        }

    reference_words = set(
        re.findall(r"\b[a-zA-Z0-9+#]+\b", expected_answer.lower())
    )

    student_words = set(
        re.findall(r"\b[a-zA-Z0-9+#]+\b", answer.lower())
    )

    if not reference_words:
        return {
            "error": "Reference answer does not contain evaluable keywords."
        }

    matched_words = sorted(reference_words.intersection(student_words))
    missing_words = sorted(reference_words.difference(student_words))

    score = (len(matched_words) / len(reference_words)) * 100

    return {
        "question": question,
        "evaluation_type": "Baseline Keyword Evaluation",
        "score_percentage": round(score, 2),
        "earned_marks": round(score / 100 * marks, 2),
        "total_marks": marks,
        "matched_words": matched_words,
        "missing_words": missing_words,
        "feedback": "Baseline scoring is based on keyword overlap. It does not understand meaning or context.",
        "pii_protection": "Applied"
    }


# -----------------------------
# BASIC ROUTES
# -----------------------------

@app.get("/")
def home():
    return {
        "project": "AgentEval Lab",
        "status": "Running",
        "version": "3.0.0"
    }


@app.get("/questions")
def get_questions():
    return load_dataset()


# -----------------------------
# FIXED DATASET BASELINE
# -----------------------------

@app.post("/evaluate")
def evaluate(request: EvaluationRequest):
    safe_answer = scrub_pii(request.answer)

    result = evaluate_answer(
        request.question_id,
        safe_answer
    )

    if "score_percentage" in result:
        dataset = load_dataset()
        question_data = next(
            (item for item in dataset if item["id"] == request.question_id),
            None
        )

        question_text = (
            question_data["question"]
            if question_data else f"Question ID: {request.question_id}"
        )

        save_evaluation(
            question_text,
            safe_answer,
            result,
            "Baseline Dataset Evaluation"
        )

    return {
        "evaluation_type": "Baseline Dataset Evaluation",
        "pii_protection": "Applied",
        "evaluation": result
    }


# -----------------------------
# CUSTOM BASELINE EVALUATION
# -----------------------------

@app.post("/evaluate-custom")
def evaluate_custom(request: CustomEvaluationRequest):
    question = request.question.strip()
    answer = scrub_pii(request.answer.strip())
    expected_answer = scrub_pii(request.expected_answer.strip())

    if not question or not answer:
        return {
            "error": "Question and student answer are required."
        }

    result = evaluate_custom_baseline(
        question,
        answer,
        expected_answer,
        request.marks
    )

    save_evaluation(
        question,
        answer,
        result,
        "Custom Baseline Evaluation"
    )

    return result


# -----------------------------
# FIXED DATASET GROQ AI
# -----------------------------

@app.post("/ai-evaluate-dataset")
def ai_evaluate_dataset(request: EvaluationRequest):
    dataset = load_dataset()

    question_data = next(
        (item for item in dataset if item["id"] == request.question_id),
        None
    )

    if question_data is None:
        return {"error": "Question ID not found."}

    safe_answer = scrub_pii(request.answer)

    try:
        result = call_groq(
            question_data["question"],
            safe_answer,
            question_data["expected_answer"],
            question_data["marks"]
        )

        save_evaluation(
            question_data["question"],
            safe_answer,
            result,
            "Groq AI Dataset Evaluation"
        )

        return {
            "question_id": request.question_id,
            "evaluation_type": "Groq AI Dataset Evaluation",
            **result,
            "pii_protection": "Applied"
        }

    except Exception as error:
        return {
            "error": "AI evaluation failed.",
            "details": str(error)
        }


# -----------------------------
# CUSTOM GROQ AI EVALUATION
# -----------------------------

@app.post("/ai-evaluate")
@app.post("/ai-evaluate-custom")
def ai_evaluate_custom(request: CustomEvaluationRequest):
    question = request.question.strip()
    answer = request.answer.strip()
    expected_answer = request.expected_answer.strip()

    if not question or not answer:
        return {
            "error": "Question and student answer are required."
        }

    safe_answer = scrub_pii(answer)

    try:
        result = call_groq(
            question,
            safe_answer,
            scrub_pii(expected_answer),
            request.marks
        )

        save_evaluation(
            question,
            safe_answer,
            result,
            "Groq AI Custom Evaluation"
        )

        return {
            "evaluation_type": "Groq AI Custom Evaluation",
            "question": question,
            **result,
            "pii_protection": "Applied"
        }

    except Exception as error:
        return {
            "error": "AI evaluation failed.",
            "details": str(error)
        }


# -----------------------------
# REPORT GENERATION
# -----------------------------

@app.post("/generate-report")
def create_report(request: ReportRequest):
    results = []
    errors = []

    for item in request.evaluations:
        result = evaluate_answer(
            item.question_id,
            scrub_pii(item.answer)
        )

        if "score_percentage" in result:
            results.append(result)
        else:
            errors.append(result)

    report = generate_report(results)

    return {
        "report": report,
        "errors": errors
    }


@app.get("/report")
def get_report():
    if not REPORT_PATH.exists():
        return {
            "error": "Report not found. Generate a report first."
        }

    with open(REPORT_PATH, "r", encoding="utf-8") as file:
        return json.load(file)


# -----------------------------
# SQL DASHBOARD API
# -----------------------------

@app.get("/api/dashboard/data")
def dashboard_data():
    try:
        results = get_results()
        total = len(results)

        average_score = (
            round(
                sum(
                    float(item["score_percentage"] or 0)
                    for item in results
                ) / total,
                2
            )
            if total else 0
        )

        return {
            "status": "success",
            "total_evaluations": total,
            "average_score": average_score,
            "evaluations": results
        }

    except Exception as error:
        return {
            "status": "error",
            "message": str(error)
        }


@app.get("/api/dashboard/history")
def dashboard_history():
    try:
        return {
            "status": "success",
            "history": get_results()
        }

    except Exception as error:
        return {
            "status": "error",
            "message": str(error)
        }


# -----------------------------
# DASHBOARD
# -----------------------------

app.mount(
    "/dashboard",
    StaticFiles(
        directory=str(DASHBOARD_PATH),
        html=True
    ),
    name="dashboard"
)