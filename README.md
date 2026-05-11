# GrissCvAn

## Backend setup (Windows / PowerShell)

This project backend does **not** require spaCy.

Use Python **3.11–3.13** (spaCy currently has issues on Python 3.14+, and this project doesn't need it).

```powershell
# from project root
py -3.13 -m venv .\venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If script execution is blocked in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Run backend

```powershell
uvicorn backend.main:app --reload
```

## Run frontend

Use any static server. Example with Python:

```powershell
cd frontend
python -m http.server 5500
```

Then open:

http://127.0.0.1:5500

## Validate skills dataset quality

```powershell
python backend/dataset_quality.py
```

Apply safe automatic fixes (normalize + dedupe):

```powershell
python backend/dataset_quality.py --fix
```
