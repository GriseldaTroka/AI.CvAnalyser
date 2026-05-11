from fastapi import FastAPI, UploadFile, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
try:
    from .extract import extract_text, extract_skills, find_missing_skills, match_job, group_skills_by_category
except ImportError:
    from extract import extract_text, extract_skills, find_missing_skills, match_job, group_skills_by_category
import os
import json
import smtplib
from pathlib import Path
from uuid import uuid4
from datetime import date, datetime
from email.mime.text import MIMEText

app = FastAPI()

TRACKER_FILE = Path("data/applications_tracker.json")
VALID_STATUSES = {"Applied", "Interview", "Offer", "Rejected", "On Hold"}

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500",
        "http://127.0.0.1:3000",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ApplicationCreate(BaseModel):
    company: str
    role: str
    status: str = "Applied"
    notes: str = ""
    applied_date: str | None = None
    reminder_email: str | None = None
    reminder_date: str | None = None


class ApplicationUpdate(BaseModel):
    company: str | None = None
    role: str | None = None
    status: str | None = None
    notes: str | None = None
    applied_date: str | None = None
    reminder_email: str | None = None
    reminder_date: str | None = None
    reminder_sent: bool | None = None


def _ensure_tracker_file() -> None:
    TRACKER_FILE.parent.mkdir(parents=True, exist_ok=True)
    if not TRACKER_FILE.exists():
        TRACKER_FILE.write_text("[]", encoding="utf-8")


def _read_applications() -> list[dict]:
    _ensure_tracker_file()
    try:
        payload = json.loads(TRACKER_FILE.read_text(encoding="utf-8"))
        if isinstance(payload, list):
            return payload
    except Exception:
        pass
    return []


def _write_applications(applications: list[dict]) -> None:
    _ensure_tracker_file()
    TRACKER_FILE.write_text(json.dumps(applications, indent=2), encoding="utf-8")


def _validate_status(status: str) -> str:
    normalized = status.strip()
    if normalized not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail=f"Invalid status '{status}'.")
    return normalized


def _validate_iso_date(value: str, field_name: str) -> str:
    try:
        date.fromisoformat(value)
        return value
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"{field_name} must be YYYY-MM-DD.") from exc


def _send_reminder_email(to_email: str, company: str, role: str, reminder_date: str, notes: str) -> None:
    smtp_host = os.getenv("JOB_TRACKER_SMTP_HOST")
    smtp_port = int(os.getenv("JOB_TRACKER_SMTP_PORT", "587"))
    smtp_user = os.getenv("JOB_TRACKER_SMTP_USER")
    smtp_pass = os.getenv("JOB_TRACKER_SMTP_PASS")
    smtp_from = os.getenv("JOB_TRACKER_SMTP_FROM", smtp_user or "")
    use_tls = os.getenv("JOB_TRACKER_SMTP_USE_TLS", "true").lower() == "true"

    if not smtp_host or not smtp_from:
        raise HTTPException(
            status_code=400,
            detail="SMTP is not configured. Set JOB_TRACKER_SMTP_HOST and JOB_TRACKER_SMTP_FROM (or JOB_TRACKER_SMTP_USER).",
        )

    message = MIMEText(
        f"Reminder for your application:\n\n"
        f"Company: {company}\n"
        f"Role: {role}\n"
        f"Reminder Date: {reminder_date}\n"
        f"Notes: {notes or 'N/A'}\n"
    )
    message["Subject"] = f"Application Reminder: {company} - {role}"
    message["From"] = smtp_from
    message["To"] = to_email

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as server:
        if use_tls:
            server.starttls()
        if smtp_user and smtp_pass:
            server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_from, [to_email], message.as_string())

@app.post("/analyze")
async def analyze_resume(file: UploadFile, job_description: str = Form(...)):
    contents = await file.read()
    file_path = f"backend/temp_{file.filename}"
    
    # Save the uploaded resume temporarily
    with open(file_path, "wb") as f:
        f.write(contents)
    
    # Extract text from resume
    text = extract_text(file_path)
    
    # Extract skills from resume
    skills_found = extract_skills(text)
    
    # Extract skills from job description
    job_skills = extract_skills(job_description)
    
    # Find missing skills
    missing_skills = find_missing_skills(skills_found, job_skills)
    found_by_category = group_skills_by_category(skills_found)
    missing_by_category = group_skills_by_category(missing_skills)
    
    # Compute match score
    score = match_job(text, job_description)
    
    # Clean up temporary file
    os.remove(file_path)
    
    return {
        "match_score": score,
        "skills_found": skills_found,
        "missing_skills": missing_skills,
        "skills_found_by_category": found_by_category,
        "missing_skills_by_category": missing_by_category
    }


@app.get("/applications")
def list_applications(q: str = "", status: str = ""):
    applications = _read_applications()

    filtered = applications
    if status.strip():
        target_status = _validate_status(status)
        filtered = [item for item in filtered if item.get("status") == target_status]

    if q.strip():
        term = q.strip().lower()
        filtered = [
            item
            for item in filtered
            if term in item.get("company", "").lower()
            or term in item.get("role", "").lower()
            or term in item.get("notes", "").lower()
        ]

    sorted_items = sorted(filtered, key=lambda item: item.get("applied_date", ""), reverse=True)
    return {"applications": sorted_items, "count": len(sorted_items)}


@app.post("/applications")
def create_application(payload: ApplicationCreate):
    company = payload.company.strip()
    role = payload.role.strip()

    if not company or not role:
        raise HTTPException(status_code=400, detail="Company and role are required.")

    status = _validate_status(payload.status)
    applied_date = payload.applied_date or date.today().isoformat()
    _validate_iso_date(applied_date, "applied_date")

    reminder_date = payload.reminder_date.strip() if payload.reminder_date else None
    if reminder_date:
        _validate_iso_date(reminder_date, "reminder_date")

    applications = _read_applications()
    item = {
        "id": str(uuid4()),
        "company": company,
        "role": role,
        "status": status,
        "notes": payload.notes.strip(),
        "applied_date": applied_date,
        "reminder_email": payload.reminder_email.strip() if payload.reminder_email else "",
        "reminder_date": reminder_date or "",
        "reminder_sent": False,
        "created_at": datetime.utcnow().isoformat(),
        "updated_at": datetime.utcnow().isoformat(),
    }
    applications.append(item)
    _write_applications(applications)
    return item


@app.put("/applications/{application_id}")
def update_application(application_id: str, payload: ApplicationUpdate):
    applications = _read_applications()
    item = next((entry for entry in applications if entry.get("id") == application_id), None)

    if not item:
        raise HTTPException(status_code=404, detail="Application not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "company" in updates:
        value = (updates["company"] or "").strip()
        if not value:
            raise HTTPException(status_code=400, detail="Company cannot be empty.")
        item["company"] = value

    if "role" in updates:
        value = (updates["role"] or "").strip()
        if not value:
            raise HTTPException(status_code=400, detail="Role cannot be empty.")
        item["role"] = value

    if "status" in updates and updates["status"] is not None:
        item["status"] = _validate_status(updates["status"])

    if "notes" in updates and updates["notes"] is not None:
        item["notes"] = updates["notes"].strip()

    if "applied_date" in updates and updates["applied_date"] is not None:
        applied_date = updates["applied_date"].strip()
        _validate_iso_date(applied_date, "applied_date")
        item["applied_date"] = applied_date

    if "reminder_email" in updates:
        item["reminder_email"] = (updates["reminder_email"] or "").strip()

    if "reminder_date" in updates:
        reminder_date = (updates["reminder_date"] or "").strip()
        if reminder_date:
            _validate_iso_date(reminder_date, "reminder_date")
        item["reminder_date"] = reminder_date

    if "reminder_sent" in updates and updates["reminder_sent"] is not None:
        item["reminder_sent"] = bool(updates["reminder_sent"])

    item["updated_at"] = datetime.utcnow().isoformat()
    _write_applications(applications)
    return item


@app.delete("/applications/{application_id}")
def delete_application(application_id: str):
    applications = _read_applications()
    remaining = [entry for entry in applications if entry.get("id") != application_id]

    if len(remaining) == len(applications):
        raise HTTPException(status_code=404, detail="Application not found.")

    _write_applications(remaining)
    return {"deleted": True, "id": application_id}


@app.post("/applications/send-reminders")
def send_due_reminders():
    applications = _read_applications()
    today = date.today()
    sent = 0
    skipped = 0

    for item in applications:
        reminder_date = (item.get("reminder_date") or "").strip()
        reminder_email = (item.get("reminder_email") or "").strip()

        if item.get("reminder_sent"):
            continue
        if not reminder_date or not reminder_email:
            skipped += 1
            continue

        try:
            due_date = date.fromisoformat(reminder_date)
        except ValueError:
            skipped += 1
            continue

        if due_date > today:
            continue

        _send_reminder_email(
            reminder_email,
            item.get("company", ""),
            item.get("role", ""),
            reminder_date,
            item.get("notes", ""),
        )
        item["reminder_sent"] = True
        item["updated_at"] = datetime.utcnow().isoformat()
        sent += 1

    _write_applications(applications)
    return {"sent": sent, "skipped": skipped, "total": len(applications)}

# Test endpoint
@app.get("/")
def home():
    return {"message": "Resume Analyzer API Running", "features": ["resume_analysis", "job_application_tracker"]}