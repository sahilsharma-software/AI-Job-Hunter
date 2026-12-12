
import re
from pathlib import Path

import pymupdf
from sqlalchemy.orm import Session, selectinload

from app.models.candidate import Candidate
from app.models.job import Job
from app.models.resume import Resume


BACKEND_ROOT = Path(__file__).resolve().parents[2]
RESUME_STORAGE_DIR = BACKEND_ROOT / "uploads" / "resumes"

MAX_SCORE_DIFFERENCE = 10


SKILL_ALIASES = {
    "Python": ["python"],
    "C++": ["c++", "cpp"],
    "Java": ["java"],
    "SQL": ["sql"],
    "FastAPI": ["fastapi"],
    "Django": ["django"],
    "Flask": ["flask"],
    "REST APIs": ["rest api", "rest apis", "restful api", "restful apis"],
    "PostgreSQL": ["postgresql", "postgres"],
    "MySQL": ["mysql"],
    "MongoDB": ["mongodb"],
    "SQLite": ["sqlite"],
    "Docker": ["docker"],
    "Kubernetes": ["kubernetes", "k8s"],
    "Git": ["git", "github"],
    "Linux": ["linux"],
    "AWS": ["aws", "amazon web services"],
    "Azure": ["azure"],
    "GCP": ["gcp", "google cloud platform"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning"],
    "NLP": ["nlp", "natural language processing"],
    "Generative AI": ["generative ai", "genai", "gen ai"],
    "LangChain": ["langchain"],
    "LLM": ["llm", "large language model", "large language models"],
    "TensorFlow": ["tensorflow"],
    "PyTorch": ["pytorch"],
    "Scikit-learn": ["scikit-learn", "scikit learn", "sklearn"],
    "Pandas": ["pandas"],
    "NumPy": ["numpy"],
    "OpenCV": ["opencv"],
    "Computer Vision": ["computer vision"],
    "Data Science": ["data science"],
    "Streamlit": ["streamlit"],
    "React": ["react", "reactjs", "react.js"],
    "JavaScript": ["javascript", "js"],
    "Node.js": ["node.js", "nodejs"],
    "HTML": ["html"],
    "CSS": ["css"],
    "Excel": ["excel", "microsoft excel"],
    "Power BI": ["power bi"],
}


def _normalize(value: str) -> str:
    return re.sub(
        r"[^a-z0-9+#.]",
        " ",
        (value or "").lower(),
    ).strip()


def _contains_term(text: str, term: str) -> bool:
    if not text or not term:
        return False

    pattern = (
        r"(?<![a-z0-9])"
        + re.escape(term)
        + r"(?![a-z0-9])"
    )

    return re.search(pattern, text, flags=re.IGNORECASE) is not None


def _canonicalize_skill(skill: str) -> str:
    normalized_skill = _normalize(skill)

    for canonical, aliases in SKILL_ALIASES.items():
        for alias in aliases:
            if normalized_skill == _normalize(alias):
                return canonical

    return skill.strip()


def _get_job_requirements(job: Job) -> list[str]:
    """
    Prefer explicitly provided required_skills.
    Otherwise identify known skills from the job title and description.
    """
    explicit_skills = job.required_skills or []

    if explicit_skills:
        requirements = [
            _canonicalize_skill(str(skill))
            for skill in explicit_skills
            if str(skill).strip()
        ]
    else:
        job_text = f"{job.title or ''} {job.description or ''}"
        requirements = []

        for canonical, aliases in SKILL_ALIASES.items():
            if any(
                _contains_term(job_text, alias)
                for alias in aliases
            ):
                requirements.append(canonical)

    return list(dict.fromkeys(requirements))


def _resolve_resume_path(path_value: str | None) -> Path | None:
    """
    Resolve a resume only when it belongs to managed resume storage.
    """
    if not path_value:
        return None

    try:
        path = Path(path_value)

        if not path.is_absolute():
            path = BACKEND_ROOT / path

        resolved_path = path.resolve()
        resolved_root = RESUME_STORAGE_DIR.resolve()

        if resolved_root not in resolved_path.parents:
            return None

        if not resolved_path.is_file():
            return None

        return resolved_path

    except (OSError, RuntimeError, ValueError):
        return None


def _extract_pdf_text(path: Path) -> str:
    """
    Extract readable text from an uploaded PDF.
    """
    try:
        with pymupdf.open(str(path)) as document:
            if document.needs_pass:
                raise ValueError("PDF is password protected.")

            text_parts = []

            for page in document:
                text_parts.append(page.get_text("text"))

            extracted_text = "\n".join(text_parts).strip()

            if not extracted_text:
                raise ValueError("PDF contains no extractable text.")

            return extracted_text

    except ValueError:
        raise

    except Exception as exc:
        raise ValueError("Unable to read resume PDF.") from exc


def _evaluate_resume(
    path_value: str | None,
    required_skills: list[str],
) -> dict:
    """
    Extract and score one resume against the job requirements.
    """
    path = _resolve_resume_path(path_value)

    if path is None:
        return {
            "available": False,
            "score": None,
            "matched_skills": [],
            "missing_skills": required_skills,
            "error": "Resume file is missing or unavailable.",
        }

    try:
        resume_text = _extract_pdf_text(path)

    except ValueError as exc:
        return {
            "available": False,
            "score": None,
            "matched_skills": [],
            "missing_skills": required_skills,
            "error": str(exc),
        }

    if not required_skills:
        return {
            "available": True,
            "score": None,
            "matched_skills": [],
            "missing_skills": [],
            "error": None,
        }

    matched_skills = []
    missing_skills = []

    for skill in required_skills:
        canonical = _canonicalize_skill(skill)

        aliases = SKILL_ALIASES.get(
            canonical,
            [skill],
        )

        found = any(
            _contains_term(resume_text, alias)
            for alias in aliases
        )

        if found:
            matched_skills.append(skill)
        else:
            missing_skills.append(skill)

    score = round(
        (len(matched_skills) / len(required_skills)) * 100,
        2,
    )

    return {
        "available": True,
        "score": score,
        "matched_skills": matched_skills,
        "missing_skills": missing_skills,
        "error": None,
    }


def select_best_resume(
    db: Session,
    candidate_id: int,
    job_id: int,
    user_id: int,
):
    """
    Select the best resume only for a candidate owned by the requesting user.
    """
    candidate = (
        db.query(Candidate)
        .filter(
            Candidate.id == candidate_id,
            Candidate.user_id == user_id,
        )
        .first()
    )

    if candidate is None:
        raise LookupError("Candidate not found.")

    job = (
        db.query(Job)
        .filter(Job.id == job_id)
        .first()
    )

    if job is None:
        raise LookupError("Job not found.")

    required_skills = _get_job_requirements(job)

    # Use the scalable Resume Library when active library entries exist.
    library_resumes = (
        db.query(Resume)
        .options(selectinload(Resume.versions))
        .filter(
            Resume.candidate_id == candidate_id,
            Resume.is_archived.is_(False),
        )
        .all()
    )
    if library_resumes:
        resume_options = []
        for resume in library_resumes:
            current_versions = [
                version for version in resume.versions
                if version.is_current
            ]
            current_version = (
                max(current_versions, key=lambda item: item.version_number)
                if current_versions else None
            )
            if current_version is None:
                result = {
                    "available": False,
                    "score": None,
                    "matched_skills": [],
                    "missing_skills": required_skills.copy(),
                    "error": "This resume has no current version.",
                }
            else:
                result = _evaluate_resume(
                    current_version.file_path,
                    required_skills,
                )
            resume_options.append({
                "resume_id": resume.id,
                "version_id": current_version.id if current_version else None,
                "name": resume.name,
                "category": resume.category,
                "version_number": (
                    current_version.version_number if current_version else None
                ),
                **result,
            })
        ranked_options = sorted(
            [
                option for option in resume_options
                if option["available"] and option["score"] is not None
            ],
            key=lambda option: option["score"],
            reverse=True,
        )
        recommendation = "REVIEW_REQUIRED"
        recommended_resume_id = None
        recommended_version_id = None
        if not required_skills:
            reason = (
                "No identifiable job skills were found. "
                "Manual review is required."
            )
        elif not ranked_options:
            reason = (
                "No current library resume is available or readable. "
                "Upload a valid resume version before selection."
            )
        elif ranked_options[0]["score"] <= 0:
            reason = (
                "No library resume matches the identified job skills. "
                "Manual review is required."
            )
        elif (
            len(ranked_options) > 1
            and ranked_options[0]["score"] - ranked_options[1]["score"]
            <= MAX_SCORE_DIFFERENCE
        ):
            reason = (
                "Resume scores are too close. "
                "Please review the options and choose manually."
            )
        else:
            best_option = ranked_options[0]
            recommendation = f"resume:{best_option['resume_id']}"
            recommended_resume_id = best_option["resume_id"]
            recommended_version_id = best_option["version_id"]
            reason = (
                f"{best_option['name']} (version "
                f"{best_option['version_number']}) has a clearly higher "
                "job-skill match score."
            )
        # Keep the legacy response fields for older frontend clients.
        backend_result = _evaluate_resume(
            candidate.backend_resume_path,
            required_skills,
        )
        ai_result = _evaluate_resume(
            candidate.ai_resume_path,
            required_skills,
        )
        return {
            "candidate_id": candidate_id,
            "job_id": job_id,
            "required_skills": required_skills,
            "recommendation": recommendation,
            "selection_status": (
                "RECOMMENDED"
                if recommended_version_id is not None
                else "REVIEW_REQUIRED"
            ),
            "reason": reason,
            "backend_resume": backend_result,
            "ai_resume": ai_result,
            "resume_options": resume_options,
            "recommended_resume_id": recommended_resume_id,
            "recommended_version_id": recommended_version_id,
        }


    backend_result = _evaluate_resume(
        candidate.backend_resume_path,
        required_skills,
    )

    ai_result = _evaluate_resume(
        candidate.ai_resume_path,
        required_skills,
    )

    recommendation = "REVIEW_REQUIRED"
    reason = ""

    if not required_skills:
        reason = (
            "No identifiable job skills were found. "
            "Manual review is required."
        )

    elif not backend_result["available"] and not ai_result["available"]:
        reason = (
            "Neither resume is available or readable. "
            "Upload valid resumes before selection."
        )

    elif backend_result["available"] and not ai_result["available"]:
        if backend_result["score"] > 0:
            recommendation = "backend"
            reason = (
                "Only the backend resume is available and "
                "it matches job requirements."
            )
        else:
            reason = (
                "The available backend resume has no matching "
                "required skills."
            )

    elif ai_result["available"] and not backend_result["available"]:
        if ai_result["score"] > 0:
            recommendation = "ai"
            reason = (
                "Only the AI resume is available and "
                "it matches job requirements."
            )
        else:
            reason = (
                "The available AI resume has no matching "
                "required skills."
            )

    else:
        backend_score = backend_result["score"]
        ai_score = ai_result["score"]

        difference = abs(backend_score - ai_score)

        if difference <= MAX_SCORE_DIFFERENCE:
            reason = (
                "Resume scores are too close. "
                "Manual review is recommended."
            )

        elif backend_score > ai_score:
            recommendation = "backend"
            reason = (
                "Backend resume has a clearly higher "
                "job-skill match score."
            )

        else:
            recommendation = "ai"
            reason = (
                "AI resume has a clearly higher "
                "job-skill match score."
            )

    return {
        "candidate_id": candidate_id,
        "job_id": job_id,
        "required_skills": required_skills,
        "recommendation": recommendation,
        "selection_status": (
            "RECOMMENDED"
            if recommendation in {"backend", "ai"}
            else "REVIEW_REQUIRED"
        ),
        "reason": reason,
        "backend_resume": backend_result,
        "ai_resume": ai_result,
    }
