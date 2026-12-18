@echo off
cd /d %~dp0
if not exist venv python -m venv venv
call venv\Scripts\activate
pip install -q -r requirements.txt
echo Starting TREKVERSE on http://localhost:8000  (first start trains the demo model, about 20 seconds)
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
