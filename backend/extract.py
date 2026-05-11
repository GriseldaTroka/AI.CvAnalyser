import pdfplumber
from docx import Document
import re
try:
    from .skills import SKILLS_LIST, SKILL_ALIASES, SKILL_CATEGORY_MAP, CATEGORY_ORDER
except ImportError:
    from skills import SKILLS_LIST, SKILL_ALIASES, SKILL_CATEGORY_MAP, CATEGORY_ORDER

aliases_by_skill = {}
for alias, canonical in SKILL_ALIASES.items():
    aliases_by_skill.setdefault(canonical, []).append(alias)


def contains_term(text, term):
    escaped_term = re.escape(term.lower())
    pattern = rf"(?<![a-z0-9]){escaped_term}(?![a-z0-9])"
    return re.search(pattern, text) is not None

# Function to extract text from PDF or DOCX
def extract_text(file_path):
    if file_path.endswith(".pdf"):
        text = ""
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text() or ""
                text += page_text + "\n"
        return text
    elif file_path.endswith(".docx"):
        doc = Document(file_path)
        text = "\n".join([p.text for p in doc.paragraphs])
        return text
    else:
        return ""

# Function to extract skills from text
def extract_skills(text):
    normalized_text = text.lower()
    found = []

    for skill in SKILLS_LIST:
        if contains_term(normalized_text, skill):
            found.append(skill)
            continue

        for alias in aliases_by_skill.get(skill, []):
            if contains_term(normalized_text, alias):
                found.append(skill)
                break

    return found

# Function to find missing skills (fuzzy-safe version)
from difflib import get_close_matches

def find_missing_skills(resume_skills, job_skills, cutoff=0.7):
    missing = []
    for skill in job_skills:
        matches = get_close_matches(skill, resume_skills, n=1, cutoff=cutoff)
        if not matches:
            missing.append(skill)
    return missing


def group_skills_by_category(skills):
    grouped = {category: [] for category in CATEGORY_ORDER}
    grouped["Other"] = []

    for skill in skills:
        category = SKILL_CATEGORY_MAP.get(skill, "Other")
        grouped.setdefault(category, []).append(skill)

    return {category: values for category, values in grouped.items() if values}

# Function to match resume with job description using TF-IDF
def match_job(resume_text, job_description):
    resume_tokens = set(re.findall(r"[a-zA-Z0-9\+\#]+", resume_text.lower()))
    job_tokens = set(re.findall(r"[a-zA-Z0-9\+\#]+", job_description.lower()))

    if not job_tokens:
        return 0.0

    overlap = len(resume_tokens.intersection(job_tokens))
    return round((overlap / len(job_tokens)) * 100, 2)