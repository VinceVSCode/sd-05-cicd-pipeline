# CI/CD Pipeline

A GitHub Actions pipeline for a small library API: every pull request must pass lint, a strict
type check, the tests and a Docker check before it can merge, and a version tag publishes the
image and deploys it to a staging environment that holds its own secrets.

## Demo

![The CI run on main: the four jobs Lint (ruff), Type check (mypy), Tests (pytest) and Docker build and smoke test, all passed](docs/media/thumbnail.png)

There is no hosted demo: the API runs on your own machine (see Quick start), and the pipeline
runs on GitHub. Another image: [the demonstration's run, where only the tests fail and the
merge is blocked](docs/media/demo.png).

## Core focus

Automating quality checks and deployment: four checks that run on every change, a merge that
is blocked while any of them fails, and a release that publishes an image and deploys it only
after the checks pass again on the tagged commit. Secrets stay in GitHub, never in the code.

## Skills demonstrated

- **GitHub Actions:** four parallel jobs, a release workflow that reuses the CI workflow, a
  deploy workflow that runs after a release or by hand, and one deployment at a time.
- **CI/CD:** the checks block a pull request; a version tag publishes the image to GitHub's
  container registry and deploys it.
- **Docker:** a small image that runs as a normal user, started and checked from outside
  before it is published, and again after it is deployed.
- **Code quality:** `ruff` for lint and formatting, `mypy` in strict mode, 139 tests.
- **Secrets management:** the staging environment holds the signing secret and the
  librarian's password. The deploy job reads them from there and passes them to the
  container by name, so they never appear in the code, on a command line or in a log.

## Quick start

With Docker, in the cloned folder:

```bash
cp .env.example .env
```

```bash
docker compose up --build
```

Then open http://127.0.0.1:8000/docs, press **Authorize** and log in as `librarian` with the
password `local-only-librarian-password` from `.env`. Anyone can read the books; adding,
changing and deleting them needs the login. These values are for your own machine only:
change them in `.env` before anyone else can reach the API.

### Run it with Python instead

Needs Python 3.12 or later.

```bash
python -m venv .venv && .venv/Scripts/activate
```

```bash
pip install -e ".[dev]"
```

```bash
uvicorn library_api.app:create_app --factory
```

It reads `.env` from the folder it starts in, so copy `.env.example` to `.env` first. On macOS
or Linux, activate the environment with `source .venv/bin/activate`.

## How it works

```
pull request ─┐
push to main ─┴─► CI ─┬─ Lint (ruff) ──────────────────┐
                      ├─ Type check (mypy) ────────────┤  all four must pass
                      ├─ Tests (pytest) ───────────────┤  before a pull request
                      └─ Docker build and smoke test ──┘  can merge into main

tag v1.0.0 ─► Release ─► CI checks ──► Publish the image ──► Deploy to staging
                         (the same     build, start, check,   environment "staging":
                          four jobs)   push to ghcr.io        pull, start with its
                                                              secrets, check, stop
```

- **The service** (`src/library_api/`): a cut-down copy of the
  [SD-02 Library API](https://github.com/VinceVSCode/sd-02-library-api). Books can be added,
  listed (paged and searched), changed and deleted; a librarian logs in for a token; `/health`
  reports the version. It keeps its data in SQLite and creates its tables and the librarian
  at start-up.
- **CI** (`.github/workflows/ci.yml`): runs on every pull request and every push to `main`.
  Each check is its own job, so each can be required: lint and formatting with `ruff` (and
  the `portfolio.json` check), `mypy --strict`, `pytest`, and a Docker job that builds the
  image, starts it with Docker Compose and checks it from outside with
  `scripts/smoke_test.py`.
- **Release** (`.github/workflows/release.yml`): a tag such as `v1.0.0` runs the four CI jobs
  again on the tagged commit. Only if they pass, it checks that the tag matches the
  package's version, builds the image, starts it with throw-away secrets, checks it, and
  pushes it to `ghcr.io/vincevscode/sd-05-cicd-pipeline:<version>`. Then it deploys.
- **Deploy** (`.github/workflows/deploy.yml`): the job runs in the GitHub environment
  `staging` and reads that environment's secrets. It pulls the published image, starts it
  with those secrets, checks it from outside (including the version it reports), then stops
  it. It can also be run by hand from the Actions tab for any published version. Only one
  deployment to staging runs at a time.
- **The smoke test** (`scripts/smoke_test.py`, standard library only): health and version,
  the OpenAPI page, reading without a token, refusing a change without a token or with a
  forged one, logging in, then adding, reading and deleting a book. It never prints the
  password or the token.

### Setting it up on GitHub

Done once, in the repository's settings on GitHub:

1. **The staging environment** (Settings > Environments > New environment, named `staging`):
   add two secrets, `JWT_SECRET` (32 characters or more, for example the output of
   `python -c "import secrets; print(secrets.token_hex(32))"`) and `LIBRARIAN_PASSWORD`
   (8 characters or more). Optionally add the variable `LIBRARIAN_USERNAME`; it defaults to
   `librarian`. Without the secrets, the deploy job stops and names the missing ones.
2. **Protect `main`** (Settings > Rules or Branches): require the four checks `Lint (ruff)`,
   `Type check (mypy)`, `Tests (pytest)` and `Docker build and smoke test` to pass before a
   pull request can merge.
3. **The image**: the first release creates the package `sd-05-cicd-pipeline` in GitHub's
   container registry. A new package is private; it can be made public in its settings.

Design choices and their trade-offs are in [docs/decisions.md](docs/decisions.md).

## Results

- **CI on `main`:** in [the first run](https://github.com/VinceVSCode/sd-05-cicd-pipeline/actions/runs/48361232251)
  all four jobs passed in 35 seconds: no lint or type findings, 139 tests, and 9 of 9
  checks against the running container.
- **A failing test blocks the merge:** [pull request 1](https://github.com/VinceVSCode/sd-05-cicd-pipeline/pull/1)
  added a test that is wrong on purpose: it expects an ISBN to be stored with its hyphens.
  In [its run](https://github.com/VinceVSCode/sd-05-cicd-pipeline/actions/runs/50367913730)
  lint, the type check and the Docker job passed, and only the tests failed (1 failed, 139
  passed). GitHub refused the merge: the pull request's merge state was `BLOCKED`, and even
  the repository's admin could not merge it, since the protection binds admins too. It was
  closed without merging.

![The demonstration's run: Lint, Type check and Docker build passed, Tests (pytest) failed](docs/media/demo.png)

Checked on this machine before the first push:

- `ruff check .`, `ruff format --check .` and `mypy` (strict) find nothing; 139 tests pass,
  also with a `.env` file in the folder.
- `docker compose up` starts the API as the normal user `library`, and the smoke test passes
  10 of 10 checks; a book added before a restart is still there after it.
- The release and deploy steps, run by hand against Docker: a tag that does not match the
  version is refused, the image passes the smoke test with throw-away secrets, and missing
  secrets stop the deploy with a message that names them.

## Tests

```bash
ruff check .
```

```bash
ruff format --check .
```

```bash
mypy
```

```bash
pytest
```

```bash
python scripts/validate_portfolio.py
```

The tests use a SQLite file in a temporary folder and call no outside service. They cover
logging in and every way a token can be refused, adding, changing, deleting, paging and
searching books, the input rules SD-02 added in its quality review (ids out of range,
control characters, plain-text search), password hashing and tokens, and what happens at
start-up. To check a running API from outside:

```bash
LIBRARIAN_PASSWORD=local-only-librarian-password python scripts/smoke_test.py http://127.0.0.1:8000
```

## Limitations

- **Staging lasts only as long as the deploy job.** It proves that the published image
  starts with the environment's secrets and works, but it leaves no address to visit.
- **One SQLite file.** Enough for a demo with one copy of the API; several copies behind a
  load balancer would need a database server such as SD-02's PostgreSQL.
- **A cut-down service.** Only books and login; members and loans stay in SD-02.
- **Secrets are only as safe as the workflows.** GitHub hides them in logs, but anyone who
  can change a workflow on `main` could read them. Branch protection and reviewers on the
  staging environment limit that.

## Considered improvements

- Deploy to a host that keeps running, so staging has an address to visit.
- Required reviewers on the staging environment, so a person approves each deployment.
- Dependabot for the Python packages and the Actions, and Actions pinned to commit hashes.
- Scan the image for known vulnerabilities and publish a signed image with a list of its
  packages.
- A coverage minimum, with the tests split in two groups: the smoke tests (the core
  paths: health, login, add, read and delete a book) must cover all of their code, 100%,
  and the other tests at least 90% of the whole. The tests job fails below either.
- Cache the Docker build between runs.

## License

MIT. See [LICENSE](LICENSE).
