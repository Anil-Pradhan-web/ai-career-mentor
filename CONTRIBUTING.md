# 🤝 Contributing to AI Career Mentor

<div align="center">

[README](README.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security](SECURITY.md) · [Architecture](docs/ARCHITECTURE.md) · [MIT License](LICENSE)

</div>

Thanks for taking the time to contribute! This project is open source under the
[MIT License](LICENSE), and contributions of every size are welcome — bug
reports, docs fixes, tests, UI polish, and features.

By participating, you agree to follow our
[Code of Conduct](CODE_OF_CONDUCT.md).

> [!TIP]
> **First contribution?** Pick a [`good first issue`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/good%20first%20issue) or [`help wanted`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/help%20wanted) issue, or scan the [Good first issues](#good-first-issues) list below. Comment on the issue before starting so we can avoid duplicate work.

---

## Table of contents

1. [Ways to contribute](#ways-to-contribute)
2. [Good first issues](#good-first-issues)
3. [Development setup](#development-setup)
4. [Running checks locally](#running-checks-locally)
5. [Branching and commits](#branching-and-commits)
6. [Pull request process](#pull-request-process)
7. [Coding guidelines](#coding-guidelines)
8. [Reporting bugs and requesting features](#reporting-bugs-and-requesting-features)
9. [Reporting security issues](#reporting-security-issues)

---

## Ways to contribute

- **Fix a bug** — reproduce it, add a regression test when possible, and open a PR.
- **Add a feature or close a Roadmap item** — see the
  [Roadmap](README.md#roadmap) and [Known limitations](README.md#known-limitations)
  in the README. Open an issue first for anything large so we can agree on the
  approach before you invest time.
- **Improve documentation** — README, code comments, docstrings, or the
  [architecture notes](docs/ARCHITECTURE.md).
- **Add or improve tests** — backend pytest coverage and frontend tests are both
  valuable (the frontend currently has no test suite).
- **Triage issues** — reproduce reported bugs, ask for missing details, or
  confirm fixes.

If you are unsure where to start, look for issues labelled
[`good first issue`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/good%20first%20issue)
or [`help wanted`](https://github.com/Anil-Pradhan-web/ai-career-mentor/labels/help%20wanted).

## Good first issues

Small, self-contained tasks that do not require deep knowledge of the codebase:

- Add frontend tests (the frontend only has a typecheck and build today).
- Add `pip-audit` or a Docker image build job to CI.
- Add a `render.yaml` deployment config.
- Improve error messages on the frontend when the backend returns `429` or `503`.
- Add docstrings to public service functions in `backend/app/modules/`.
- Fix typos or stale instructions in the README and CONTRIBUTING docs.

## Development setup

See the [Getting started](README.md#getting-started) section of the README for
the full walkthrough. Quick version:

### Prerequisites

- Python 3.13+
- Node.js 22+
- At least one AI key: `GROQ_API_KEY` or `GOOGLE_API_KEY`
  (tests run without any keys or network access)
- PostgreSQL and Redis are optional locally — SQLite and in-memory fallbacks work

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # add your keys
uvicorn app.main:app --reload --port 8000
```

On Windows, set `PYTHONPATH=.` first if you get import errors.

### Frontend

```bash
cd frontend
npm ci
cp .env.example .env.local         # or create .env.local from the README
npm run dev
```

App: http://localhost:3000 · API docs: http://localhost:8000/docs

### Docker Compose (optional)

See [Run with Docker Compose](README.md#run-with-docker-compose-optional).

---

## Running checks locally

Please run the relevant checks before opening a pull request. CI runs the same
commands.

### Backend

```bash
cd backend
python -m compileall -q app tests
pip install ruff && ruff check app tests --select E9,F63,F7,F82
pytest -q
```

### Frontend

```bash
cd frontend
npm run lint
npm run build
```

Never commit real API keys, `.env` files, `dev.db`, or secrets. `.env.example`
files must contain placeholders only.

> [!CAUTION]
> If you accidentally committed a secret, rotate the key immediately and follow [SECURITY.md](SECURITY.md). Do not just delete it in a follow-up commit.

---

## Branching and commits

- Fork the repo and create a branch from `main`:
  - `feat/short-description` for new features
  - `fix/short-description` for bug fixes
  - `docs/short-description` for documentation
  - `chore/short-description` for tooling, CI, or refactors
- Keep each pull request focused on one change.
- Write clear commit messages in the imperative mood, e.g.
  `fix(resume): reject PDFs over 5 MB with a clear error`.
  [Conventional Commits](https://www.conventionalcommits.org/) style is
  preferred but not required.
- Rebase on the latest `main` before requesting review if your branch is behind.

## Pull request process

1. Open an issue first for non-trivial features or refactors.
2. Fill in the pull request template — describe **what** changed and **why**.
3. Link the related issue (`Closes #123`).
4. Make sure CI is green (backend tests, Postgres migrations, frontend
   typecheck/build/audit).
5. Add a short note in the PR description if you changed behaviour, config
   variables, or the README.
6. A maintainer will review and may ask for changes. Once approved, the
   maintainer merges.

## Coding guidelines

- **Backend:** Python 3.13, FastAPI, Pydantic v2. Keep routers thin; put
  business logic in services and persistence in models/repositories. Handle
  timeouts, rate limits, and external-provider failures explicitly. Do not
  suppress errors without a fallback.
- **Frontend:** React 18 + TypeScript in strict mode. Keep API calls in the
  services layer and avoid `any`.
- **Style:** match the surrounding code and naming. Keep diffs small and
  readable.
- **Tests:** add or update tests for behaviour changes. Backend tests must run
  offline without API keys.
- **Docs:** update the README or `docs/ARCHITECTURE.md` when behaviour, setup,
  or configuration changes.

## Reporting bugs and requesting features

Use the issue templates:

- [Bug report](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/new?template=bug_report.yml)
- [Feature request](https://github.com/Anil-Pradhan-web/ai-career-mentor/issues/new?template=feature_request.yml)

Please include steps to reproduce, expected vs actual behaviour, and your
environment (OS, Python/Node version, local vs Docker). For UI issues,
screenshots help.

## Reporting security issues

Do **not** open a public issue for vulnerabilities. Follow the process in
[SECURITY.md](SECURITY.md).

---

By contributing, you agree that your contributions will be licensed under the
[MIT License](LICENSE).
