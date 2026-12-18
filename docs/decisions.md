# Design decisions

One page on the choices made in this project and their trade-offs. "Owner" marks a choice
made by the project owner; the others were made while building it.

| Date | Decision | Options considered | Why this one |
|---|---|---|---|
| 2026-12-09 | The deploy job targets a GitHub environment `staging` on the runner: it pulls the published image, starts it with the environment's secrets, checks it, then stops it (owner) | a real deployment with a lasting address (Wasmer Edge's free plan) | No outside account or cost, and it still proves the published image starts with the environment's secrets and works. |
| 2026-12-09 | `main` is protected: the four checks must pass before a pull request can merge (owner) | no protection | Without it, a failing test only turns the checks red; the merge would still be possible. |
| 2026-12-18 | The protection on `main` binds admins too: every change, including the owner's, goes in through a pull request whose four checks pass (owner) | let admins bypass the rules | The blocked merge in the demonstration holds for everyone, and the later changes to this repository show the pipeline at work. |
| 2026-12-09 | The sample service copies SD-02's books and login, on SQLite (owner) | books only; the whole of SD-02 with PostgreSQL | Small enough to read quickly. The login gives the deploy job a real secret to keep: the key that signs tokens. SQLite needs no database service in CI. |
| 2026-12-09 | Four separate CI jobs instead of one with four steps | one job | Each job is its own check on a pull request, so each can be required, and a failure names the kind of problem. They also run at the same time. |
| 2026-12-09 | The release reruns the CI workflow on the tagged commit (`workflow_call`) before publishing | trust the checks of the earlier push | A tag can point at a commit that never passed CI; nothing is published unless it passes now. |
| 2026-12-09 | The tag must match `__version__`, and the image is started and checked before it is pushed | push whatever was built | A wrong tag, or an image that does not start, never reaches the registry. |
| 2026-12-09 | Deploy is its own workflow, called by the release and runnable by hand, with one deployment at a time | a step inside the release | The same job deploys a new release or redeploys an older version, and two deployments never overlap. |
| 2026-12-09 | Secrets reach the container as `-e NAME`, taking the value from the step's environment | `-e NAME=value` | The value never appears on a command line, where a process list or a log could show it. |
| 2026-12-09 | `mypy` in strict mode with the pydantic plugin, over the code, scripts and tests | the default mode; code only | Strict mode refuses missing type hints and silent `Any`; the plugin understands the settings and the request models. |
| 2026-12-09 | Tables are created at start-up, without migrations | Alembic, as in SD-02 | Two tables that do not change; migrations would add a tool and a step for nothing here. SD-02 shows them. |
| 2026-12-09 | The librarian is created at start-up from `LIBRARIAN_USERNAME` and `LIBRARIAN_PASSWORD`, if missing | SD-02's seed script | The deployed container needs a login without a separate command; an existing librarian keeps its password. |
| 2026-12-09 | The container runs as a normal user with its data in a volume, and Compose publishes the port on 127.0.0.1 only | root; all network interfaces | Fewer rights inside the container, and the local example secrets are not reachable from the network. |

## Trade-offs

- Staging is a container on GitHub's runner that lives only for the deploy job. It proves
  the image and the secrets work together, but there is no address to visit afterwards.
- SQLite keeps CI simple, but one file serves one copy of the API.
- The release runs the checks twice for a commit already checked on `main`. That costs a
  few minutes per release, in exchange for never publishing an unchecked commit.
