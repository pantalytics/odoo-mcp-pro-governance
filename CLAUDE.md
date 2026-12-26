# Claude Code Context

Project context for Claude Code AI assistant working in this repo.

## Module Overview

**pan_mcp_pro_governance** — Free €0 companion app to **MCP Pro**, the AI connector for Odoo. Distributed via Odoo App Store under the listing name "MCP Pro Governance". The manifest name starts with the app's name: the Pantalytics app store reads everything before the first dash as the name, the rest is the search tail.

The actual MCP server (which connects Odoo to Claude/ChatGPT/Cursor/Gemini) runs *outside* Odoo — see [odoo-mcp-pro](https://github.com/pantalytics/odoo-mcp-pro) (open source) and the hosted SaaS at `pantalytics.com/apps/odoo-mcp-server`. This addon installs *inside* the customer's Odoo and is the operator-facing visibility/oversight surface.

For the full three-repo family map see [docs/research/07_related_repos.md](docs/research/07_related_repos.md).

## Design & Feedback

- **UI design rules** for this module: [docs/dev/design.md](docs/dev/design.md). Bound to Pantalytics design philosophy at [brand.pantalytics.com/en/design-philosophy](https://brand.pantalytics.com/en/design-philosophy). Touching menus/views/forms? Read it first.
- **Feedback loops** for "how do I know my change is good?": [docs/dev/FEEDBACK.md](docs/dev/FEEDBACK.md). Lists every loop from pre-commit (<2s) to CI (~6 min) and which to use when.
- **Documentation workflow**: [docs/README.md](docs/README.md). **Odoo Knowledge is the master for end-user help** (pantalytics.odoo.com → Help → MCP Pro Governance) — edit there, not in markdown. `docs/dev/`, `docs/adr/`, `docs/research/` stay GitHub-only. `docs/user/` is parking for un-migrated content only. No docs on pantalytics.com.

## What this module actually does

Two product surfaces, two dependencies. Almost all of v0.4 is `_inherit`
overrides on existing Odoo / OCA models, not new models.

**Surface 1 — roles and scoped API keys** (added in v0.3, hardened in v0.4):
- A user's rights come from a role (`res.users.role_line_ids`, on the
  Access Rights page) or from the standard group widget; the form shows
  one of the two (v1.26, see docs/dev/design.md). The OCA sync
  `set_groups_from_roles()` replaces the user's groups with the role's
  closure; "no roles" leaves the groups alone (#27). Two exceptions:
  `base.group_multi_company` follows the user's companies, as core does (#57),
  and `base.group_system` is never added or removed by the sync; a user who
  has it keeps its closure (#60). Administrator is a per-user choice.
- Each `res.users.apikeys` row can bind to a single `res.users.role`
  via `x_role_id`, as an optional narrower scope. State (`x_state` = active / suspended / revoked) +
  observability fields (`x_last_used`, `x_use_count`).
- During a request authenticated by a role-bound key, the user's
  effective groups are narrowed to the role's groups.
- Narrowing is at the source: `res.users._get_group_ids` and
  `res.users._compute_all_group_ids`. Cache-bypassing overrides on
  `ir.model.access._get_allowed_models` and `ir.rule._compute_domain`
  ensure the narrowing reaches every consumer.
- Both `/json/2/*` (modern bearer) and `/jsonrpc` (legacy) routes go
  through our `_check_credentials` override. Thread-local fallback for
  legacy path; `ir.http._dispatch` clears it per request.

**Surface 2 — audit log** (added in v0.2):
- Reuses OCA `auditlog` (vendored as `pan_mcp_auditlog/` since v1.2.0
  — see ADR-013): `auditlog.http.request`, `auditlog.http.session`,
  `auditlog.log`, `auditlog.log.line`. Model technical names unchanged
  from upstream; only the module slug was renamed for the App Store.
- `post_init_hook` in [hooks.py](pan_mcp_pro_governance/hooks.py) seeds
  draft `auditlog.rule` records for sale.order, res.partner,
  account.move, crm.lead, product.template, stock.picking — only for
  models whose owning module is installed.

**Dropped in v1.10:** `mcp.governance.agent.identity` (was parked
since v0.4). OCA `auditlog` already carries `user_id` per request,
which is enough attribution for current scope. The migration in
`migrations/19.0.1.10.0/pre-migration.py` drops the table. ADR-004
is superseded.

**Dropped in v0.2:** `mcp.governance.audit.log` and
`mcp.governance.api.call.log` from v0.1. The migration in
`migrations/19.0.0.2.0/pre-migration.py` drops the empty tables.

## Development Principles

1. **Odoo 19 compatibility** — verify before every commit
2. **Minimal footprint** — stay close to standard Odoo
3. **Companion positioning** — never make this app *do* what the MCP server does; it observes and governs
4. **No call-home** — telemetry, auto-signup, external POSTs are forbidden by the App Store guidelines and our positioning
5. **Lean implementation** — prefer configuration over code, reuse Odoo native features

### Odoo 19 checklist (verify before commit)

- [ ] No `attrs` in views → use `invisible`, `readonly`, `required` directly
- [ ] No `numbercall` on cron jobs (deprecated)
- [ ] Stored computed fields have `@api.depends` decorator
- [ ] Use `groups` attribute for field access control
- [ ] XML ids follow pattern: `module_name.record_name`
- [ ] Bump version in `__manifest__.py` (format: `19.0.X.Y.Z`) when DB schema changes
- [ ] Custom fields use `x_` prefix (see Conventions)

### Odoo major-upgrade checklist (verify when bumping Odoo version)

- [ ] Field-widget `res_user_group_ids` still registered, and
      `res.groups._get_view_group_hierarchy()` still returns the
      `{categories, privileges, groups}` shape the widget expects.
      We reuse it on the role form — see
      [docs/dev/role-form-access-rights-widget.md](docs/dev/role-form-access-rights-widget.md).
- [ ] `res.groups.privilege` model still present (Odoo 19 introduced it;
      future versions may rework).
- [ ] The group-resolution seams per version still hold — see the table in
      [docs/dev/odoo-17-narrowing.md](docs/dev/odoo-17-narrowing.md). In
      particular `_mcp_compute_domain_narrowed` in `models/ir_rule.py`
      mirrors core's `_compute_domain` body for 17/18; if a version below
      19 changes how record rules intersect with groups, that copy goes
      stale silently.

## Conventions

### `x_` prefix on custom fields (Odoo.sh requirement)

All fields specific to this module's domain use the `x_` prefix. Examples:

```python
x_user_id = fields.Many2one(...)
x_provider = fields.Selection(...)
x_api_call_count = fields.Integer(...)
```

**Keep without prefix** (Odoo standard fields, override or reuse):

- `name`, `active`, `sequence`, `state`, `display_name`, `create_date`, `write_date`

When a field's semantic meaning is *new* to the domain (e.g. "the technical user the agent operates as"), prefix even if a similar standard name exists — write `x_user_id`, not `user_id`.

### Other conventions

- XML ids: `view_mcp_governance_<model>_<viewtype>` for views, `action_mcp_governance_<model>` for actions, `menu_mcp_governance_<area>` for menus
- Selection fields: lowercase keys, capitalized labels (`("anthropic", "Anthropic (Claude)")`)
- All custom models use `mcp.governance.*` dotted naming
- Tests: `TransactionCase` for ORM, `HttpCase` for tours
- Ruff: line length 100, double quotes, black-compatible

## Key Files

| File | Purpose |
|---|---|
| `models/res_users.py` | `_get_group_ids` and `_compute_all_group_ids` overrides — the source of narrowing. Plus `_get_api_key_role()` helper that reads role-id from session + thread-local. Overrides `_check_uid_passwd` (17/18: the classmethod `check`) to check the API key and re-apply its role and audit id on every call: the parent is `ormcache('uid', 'passwd')`, so on cache hits the `_check_credentials` chain is skipped. Which key a password is comes from an ormcache; its state, expiry and role are read from the database on every call, so a suspended, revoked, expired or deleted key is refused at once in every worker. |
| `models/res_users_apikeys.py` | Adds `x_role_id`, `x_state`, `x_last_used`, `x_use_count` to the native API key model. Overrides `_check_credentials` to stash role-id on both session and thread-local (cache-miss path) and to push the api-key id into the audit-request snapshot. Manages a per-thread storage in `_mcp_thread_local`. |
| `models/res_users_apikeys_description.py` | Wizard inherit: adds the optional Role dropdown filtered to the user's own roles. Carries the role over to the freshly-generated key in `make_key` and into the "API Key Ready" context. |
| `models/res_users_apikeys_show.py` | Adds `x_role_id` to the abstract "API Key Ready" model so the form can show "Rights: <role>". |
| `models/res_users_role.py` | Role-form helpers: Odoo 19 access-rights widget hierarchy, "copy from user" seed, the API Keys smart button (`x_apikey_count`), and `x_read_only` (a key bound to the role gets no write/create/unlink; seeded role `role_mcp_read_only`, ADR-015). The Users smart button lives in `pan_mcp_user_role`. |
| `models/ir_model_access.py` | Bypasses parent's ormcache(uid, mode) when an API-key role is active, then re-runs the same SQL with the narrowed group ids. Plus `_make_access_error` rewrite for clearer role-context messages. |
| `models/ir_rule.py` | Adds `_mcp_api_key_role_id` to `_compute_domain_keys` so the rule-domain cache differentiates per role. Threads the role id through `env.context` during a narrowed call. |
| `models/ir_http.py` | Resets the API-key role thread-local at the start of every request so a UI session that follows an API-key request on the same worker thread is not inadvertently narrowed. Also snapshots werkzeug request context (path, url_root, session sid, uid) on a thread-local before `super()._dispatch`, so the audit-log capture can still see what was hit on legacy `/jsonrpc` and `/xmlrpc` — Odoo's `dispatch_rpc()` pops the request via `borrow_request()`, leaving `request` unbound during execute_kw. |
| `models/auditlog_http_request.py` | `_inherit` on `auditlog.http.request`. Adds the `x_api_key_id` column and the regex that derives `x_model` / `x_method` from `/web/dataset/call_kw/...` and `/json/2/...` paths. Overrides `current_http_request()` with a snapshot fallback so legacy `/jsonrpc` and `/xmlrpc` calls (where werkzeug `request` is unbound) still produce a linked HTTP request row. |
| `models/auditlog_http_session.py` | `_inherit` on `auditlog.http.session`. Mirrors the snapshot fallback in `current_http_session()` for legacy RPC paths. `name` holds a digest of the session id (`_session_digest` in `pan_mcp_auditlog`), never the id: that is a login credential. |
| `models/auditlog_rule.py` | `_inherit` on `auditlog.rule`. Adds the `x_scope` selection (all / browser / api / users) plus the `x_user_ids` and `x_apikey_ids` targets. Overrides `create_logs` to gate on `_mcp_should_log_request(uid)`, so a rule can scope itself to UI-only or to specific API keys without disabling the upstream audit. |
| `hooks.py` | `post_init_hook` seeds draft `auditlog.rule` rows for installed AI-target models. |
| `migrations/19.0.0.2.0/pre-migration.py` | Drops the two v0.1 governance log tables on upgrade. |
| `migrations/19.0.1.10.0/pre-migration.py` | Drops the `mcp_governance_agent_identity` table on upgrade. |
| `views/mcp_governance_apikeys_views.xml` | The API key wizard inherits (Role dropdown), the kanban inherit (shows role + state + use count), the show-form inherit (rewrites the "full access" warning), and the top-level "API Keys" act_window for the MCP Pro menu. |
| `views/mcp_governance_api_call_log_views.xml` | Window action over `auditlog.http.request` re-using OCA's views. |
| `views/mcp_governance_menus.xml` | Top-level "MCP Pro" + Audit Log + API Keys + Configuration → Audit Rules. |
| `security/mcp_pro_governance_groups.xml` | User / Manager groups; imply `pan_mcp_auditlog.group_auditlog_*`. |
| `security/ir.model.access.csv` | ACL row for the `mcp.governance.get_started` landing page model. |
| `tests/test_*.py` | Unit tests (TransactionCase) + web tours. |
| `static/description/index.html` | App Store listing HTML (no external links allowed). |
| `static/src/js/tours/` | Web tours for HttpCase tests. |

## Local Docker setup

Each addon repo has its own `.local/` (gitignored) with `docker-compose.yml` + `odoo.conf`. A shared Dockerfile lives at `~/Documents/GitHub/.docker/Dockerfile` and Enterprise source at `~/Documents/GitHub/odoo-enterprise/`.

```
~/Documents/GitHub/
├── .docker/Dockerfile                ← Shared image (Enterprise + deps)
├── odoo-enterprise/                  ← Odoo 19 Enterprise source
└── odoo-mcp-pro-governance/          ← Bundle: 3 sibling addon folders
    ├── pan_mcp_auditlog/             ← Vendored OCA auditlog (renamed)
    ├── pan_mcp_user_role/            ← Vendored OCA base_user_role (renamed)
    ├── pan_mcp_pro_governance/       ← The governance addon proper
    └── .local/                       ← This repo's dev config (gitignored)
        ├── docker-compose.yml        ← bind-mounts the repo root
        └── odoo.conf
```

No separate OCA clones needed since v1.2.0 — the two OCA addons are
bundled in this repo as `pan_mcp_auditlog/` and `pan_mcp_user_role/`.
If you previously had `oca-server-tools` and `oca-server-backend`
cloned as bind mounts, remove them from `docker-compose.yml` to avoid
model-name conflicts (the bundled folders and OCA originals both
declare `auditlog.rule`, `res.users.role`, etc.).

Container filesystem:

```
/opt/odoo/odoo-enterprise/         ← COPIED into image (rebuild on Enterprise change)
/mnt/extra-addons/pan_mcp_pro_governance/  ← BIND MOUNT from host (live editing)
/var/lib/odoo/                     ← NAMED VOLUME (persistent filestore)
/etc/odoo/odoo.conf                ← BIND MOUNT
```

### First-time setup

```bash
make build       # rebuild image (only when Dockerfile changes)
make up          # start Odoo + Postgres in background
make install     # install module on a fresh DB named 'dev'
```

Then open <http://localhost:8069>, login `admin` / `admin`, DB `dev`.

### Inner loop

| What changed | What to do |
|---|---|
| Python (models, methods) | `--dev=all` auto-reloads — refresh browser |
| XML views | `--dev=all` reads from disk — refresh browser |
| Manifest, new field, ACL CSV, data XML | `make upgrade` |
| OWL JS / SCSS | hard refresh on `/web?debug=assets` |

### Common targets

```bash
make logs         # tail Odoo logs
make shell        # exec bash inside Odoo container
make restart      # restart Odoo (rare; --dev=all usually obviates this)
make upgrade      # apply schema/manifest changes (-u pan_mcp_pro_governance)
make test         # fresh DB + install + run all module tests
make test-one TAG=:TestAgentIdentity.test_lifecycle_transitions
make lint         # pre-commit on all files
make e2e          # Playwright screenshot capture (for App Store assets)
make clean        # drop test_* databases
```

## Common Tasks

### Adding a new field

1. Add `x_field_name = fields.X(...)` to the appropriate model
2. Add the field to the relevant view XML
3. Bump manifest version (`__manifest__.py`)
4. `make upgrade` to apply schema change
5. Refresh browser

### Adding a new model

1. Create `models/<name>.py`
2. Register in `models/__init__.py`
3. Create `views/mcp_governance_<name>_views.xml` (tree/form/search/action)
4. Add menu entry in `views/mcp_governance_menus.xml`
5. Add ACL rows in `security/ir.model.access.csv`
6. Register view file in `__manifest__.py` `data` list
7. Bump manifest version
8. `make upgrade`

### Adding a UI test (web_tour)

1. Write tour in `static/src/js/tours/<name>_tour.js` (registered via `registry.category("web_tour.tours").add(...)`)
2. Add file to manifest `assets` block (`web.assets_backend`)
3. Write `tests/test_<name>_tour.py` extending `HttpCase`, calling `self.start_tour(...)`
4. Tag with `@tagged('post_install', '-at_install')`
5. Run via `make test-one TAG=:TestNameTour`

## App Store positioning rules

- This app is €0, AGPL-3, listed under name "MCP Pro Governance" on Odoo App Store. License is AGPL-3 from v0.2.0 because we depend on OCA `auditlog` (AGPL-3).
- `static/description/index.html` allows ONLY `mailto:` and YouTube canonical anchors. **No `https://pantalytics.com` anchors** in listing HTML.
- The in-app CTA promoting the MCP Pro SaaS lives in a single discreet menu item (planned: Configuration → About) — not banners on every view.
- Manifest must drop "promised future features" before submission — reviewers flag those as misleading.
- Always test fresh-DB install: `make test` on a new container — failed install = top App Store takedown trigger.

See [.claude memory](docs/research/07_related_repos.md) and `~/.claude/projects/.../memory/` for full positioning decisions.

## Upgrades run next to live crons

CloudPepper runs `-u` while the old service and its crons keep running, and
crons cannot be paused (confirmed by CloudPepper, 30-11-2026). Odoo upgrades in
repeatable read, so a cron writing the same rows makes PostgreSQL abort the
upgrade. The host restarts on the new code anyway, over the old schema:
`column ... does not exist` on every request (Juffermans prod, 26-11-2026).

- Bump `version` in `__manifest__.py` on every change to a module. Without a
  higher version no host runs `-u`.
- New stored field with a default on a table a cron writes: create the column
  in a pre-migrate, `ALTER TABLE t ADD COLUMN IF NOT EXISTS c <type> DEFAULT <value>`.
  PostgreSQL does that without touching rows, and Odoo then skips its own fill.
- Rewriting rows of such a table (data migration, rename, new stored compute):
  deactivate the cron first, release, check the installed version, reactivate.
- Keep per-run cron state (last run, cursors) in its own table, not on the
  business table. Make crons idempotent: jobs that came due during the restart
  run once afterwards.
- After a release with a schema change, compare `latest_version` per instance
  with the manifest. A failed upgrade also shows in CloudPepper's notification
  center.

Full rule: vault `💻 Product/Odoo/Technical/Custom module conventies.md`.

## Branches and environments

Release route decided 1-12-2026 (vault `💻 Product/Infra/Release route per kind of project`):

- `main` is **staging**. Work in feature branches and open PRs against `main`. CloudPepper
  staging instances follow `main` and update on every push (auto-update and auto-upgrade on).
- Version branches (`19.0`, and `18.0`/`20.0` where they exist) are **production**. Update
  them only by promoting `main` into them; never commit to a version branch directly.
  Production instances do not auto-update.
- A customer in a freeze before go-live (Juffermans until 4-1-2027) gets a version-branch
  change on production only through a deliberate deploy.
- CloudPepper stores the branch and the deploy flags per instance, even though the addon
  has one id. A restore or refresh of staging turns the flags off: check them in the
  dashboard afterwards, one flag per call.
