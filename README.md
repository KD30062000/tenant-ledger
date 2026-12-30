1. Python 3.12 on macOS/Linux — `python3.12 -m venv .env312 && source .env312/bin/activate`
2. `python -m pip install -r requirements.txt && python manage.py migrate`
3. Run tests with `python -m pytest -q` or `python manage.py test`.
4. Local demo only — `export LEDGER_KEYS='{"demo":["northbridge","alex","advisor"],"lookup":["northbridge","sam","support"]}'`
5. `python manage.py runserver 127.0.0.1:8000 --noreload` then try [API examples](API.md). See the [developer guide](DEVELOPMENT.md).
