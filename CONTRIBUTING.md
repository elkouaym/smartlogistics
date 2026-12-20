# Contributing

Thanks for your interest. SmartLogistics is a portfolio project, but issues and pull requests are welcome.

## Set up

```bash
# Backend (Python 3.13)
python -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
cd backend && python -m smartlogistics.manage init-db --reset --seed && cd ..

# Frontend (Node 22)
cd frontend && npm install && npm run build && cd ..

# Run
cd backend && python -m smartlogistics.manage run   # http://127.0.0.1:8000
```

## Before opening a pull request

| Check | Command |
|---|---|
| Backend tests | `cd backend && python -m pytest` |
| Backend types | `cd backend && python -m mypy` |
| Frontend types and unit tests | `cd frontend && npm run typecheck && npm test` |
| End-to-end and accessibility tests | `python -m playwright install chromium && cd e2e && python -m pytest` (needs `frontend/dist`) |
| Line coverage | `python scripts/line_coverage.py` |

## Conventions

- Commits follow [Conventional Commits](https://www.conventionalcommits.org/): `feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `ci:`, `chore:`.
- Business rules live in `backend/smartlogistics/domain` as pure functions with unit tests. Services own transactions; repositories own SQL.
- Interface text is in French; code, comments and documentation are in English.
- Never commit a `.env` file, a database file or real personal data. Demo data must stay fictional.
- UI changes: keep contrast at AA in both themes, give every control a label, and check 390, 768 and 1366 px widths.
