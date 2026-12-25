# Changelog

All notable changes to this module are documented here. Format loosely
follows [Keep a Changelog](https://keepachangelog.com/).

## [Unreleased]

### Security
- **An API key can no longer change the email address of its own user.**
  Password resets go to that address, so whoever held the key could take over
  the full login. A read-only key can now change nothing on its owner's user
  record. Reported by [kta1kri](https://github.com/kta1kri).
- **The audit log stores a digest of the session id, not the id itself.** The
  requests of one session still group together. The upgrade replaces the ids
  that were stored before; a daily job does the same for any id the old version
  still writes while the upgrade runs.
- **Suspending or revoking an API key, or changing its role, applies to its
  next call.** Over XML-RPC and JSON-RPC, a cached login could keep the old
  state and role in force. An expired or deleted key is refused on its next
  call too.

### Added
- **Read-only API keys.** A role has a "Read only" switch. A key bound to
  such a role reads what the role reads and cannot create, change or delete
  anything. The new role "AI read-only" has it on, so a read-only key is one
  pick in the key wizard (#71).
- **The API Keys list shows when a key expires.** Odoo itself stops and
  removes a key after its expiry date; the list now shows that date.

### Changed
- **MCP Pro, Audit Log and User Roles have the icon with the blue ring again.**
  19.0.1.27.1 had another one. The upgrade also puts it back in the MCP Pro menu.

### Fixed
- **An upgrade that lags behind the new code no longer blocks access roles.**
  The new "Read only" column is left out of the standard read of a role, so
  roles stay readable until the upgrade has created it.
- **Button icons on Odoo 20.** Odoo 20 ships no Font Awesome, so every
  button written as `icon="fa-..."` (Access Rights, Record Rules, Users,
  API keys, delete, open log) showed no icon. `static/src/scss/button_icons.scss`
  draws the Material symbol from Odoo 20's subset in its place; the rules only
  match Odoo 20's markup, so 17, 18 and 19 keep Font Awesome.
- **The users list shows each user's access role.** The roles column was
  always empty: Odoo's Discussion app has its own "User Roles" field under
  the same technical name, and it replaced ours. The column now reads the
  access role, is called "Access role", and can be hidden.
- **Dutch users see "Toegangsrol".** The vendored Dutch translations still
  pointed at the old OCA module name, so Odoo skipped them and the role
  field showed in English. The role field, its list column and the help
  text on the Access Rights tab now have Dutch translations.
- **A role line added on its own updates the user's rights at once.** A role
  line created or changed through the API, an import or the role's Users list
  did not sync the user's groups until the next save of the user or the
  3-hourly cron (#60). It syncs in the same call now.
- **Reverting an audit rule no longer disables other modules' user writes.**
  Setting an audit rule back to draft pinned the `write` that was current when
  the rule was patched onto the model class. When that happened during the
  audit log's own install, every module loaded after it lost its `write` on
  users, the role sync among them (#59). The revert now removes the patch, so
  the method resolves through all modules again.

### CI
- The tests of the two vendored addons run with ours, in one process (#20).
- `websocket-client` is installed, so the web tour runs; a skipped tour now
  fails the job (#63).

pan_mcp_pro_governance 19.0.1.27.5, pan_mcp_user_role 19.0.1.0.15, pan_mcp_auditlog 19.0.1.0.8.

## [19.0.1.26.6] - 2026-11-16

### Fixed
- **Making a user with a role Administrator now sticks.** Setting the Role
  radio on the user form to Administrator and saving jumped straight back to
  User: the save ran the role sync, which replaced the user's groups with the
  role's. Administrator is now a choice per user, as in standard Odoo. The
  role sync never adds or removes it, and a user who has it keeps everything
  it implies. A role edit or the 3-hourly cron can therefore never take an
  administrator's rights away. A role that implies Administrator no longer
  hands it out through the sync (#60).

pan_mcp_pro_governance 19.0.1.26.6, pan_mcp_user_role 19.0.1.0.11.

## [19.0.1.26.5] - 2026-11-16

### Fixed
- **A user with a role and more than one company keeps seeing the company
  field.** Odoo gives a user the Multi Companies group as soon as they get a
  second company. The role sync then replaced the user's groups with the
  role's, which never holds that group, so it was gone again right away: the
  user could switch company but saw no company on invoices, journals or lists.
  The sync now follows Odoo's rule for that group (more than one company),
  so the role cron, every 3 hours, also gives it back to users who lost it
  before this fix (#57).

pan_mcp_pro_governance 19.0.1.26.5, pan_mcp_user_role 19.0.1.0.10.

## [19.0.1.26.4] - 2026-11-05

### Fixed
- **No more serialization errors from the API-key usage counter.** Two
  parallel calls on one key both updated its row inside the request, so
  one waited for the other and then failed ("could not serialize access
  due to concurrent update"). The counter now runs in its own short
  transaction and skips a row another call is updating (#55).

## [19.0.1.26.3] - 2026-10-27

### Fixed
- **API-key wizard offers every role you cover, not only your own.** A
  role you were not assigned to never showed in the Role dropdown, even
  when you held all its groups. Odoo 19 counts a role's own backing
  group among its groups, and only members hold that one (#48).

## [19.0.1.26.2] - 2026-10-23

### Fixed
- **User form: adding a role hides the rights widget right away.** It
  only disappeared after Save, so a new user showed the role and the
  widget side by side. A role line takes its "active" from its user, and
  an unsaved line counted as archived.
- The "Access role" tooltip now says that empty means rights by hand.

pan_mcp_pro_governance 19.0.1.26.2, pan_mcp_user_role 19.0.1.0.9.
Existing databases need `-u pan_mcp_user_role`.

## [19.0.1.26.0] - 2026-10-08

Roles are back on users. v1.24 hid role assignment (#26) because
assigning a role replaces the user's groups; that is now the point.

### Changed
- **User form: role or rights, never both.** The Access Rights page
  starts with one field, "Access role". Empty: the standard group widget
  shows below it. Set: the widget is hidden and rights come from the role
  (one click through the field's arrow). The OCA "managed by roles" alert
  is gone. Validity dates are optional, hidden list columns.
- **Role form** counts instead of listing: smart buttons "Users" and
  "API Keys", no "Users" page. The "Learn more" link is gone.
- **API-key wizard**: one heading and one field per step. The tip banner,
  the three explainer paragraphs, the "Learn more" link and the italic
  "No role" line are replaced by a placeholder ("No role, same rights as
  you") and a one-sentence tooltip on each field.
- **API Key Ready** shows "Rights: <role>" (or "Same as your account")
  and a one-sentence warning.

pan_mcp_pro_governance 19.0.1.26.0, pan_mcp_user_role 19.0.1.0.7.
Existing databases need `-u pan_mcp_user_role` as well. Supersedes #26
and #38.

## [19.0.1.25.1] - 2026-10-05

### Changed
- Manifest name starts with the app's name, "MCP Pro Governance", so the
  Pantalytics app store (which reads the name up to the first dash) shows
  the app and not the platform. The search tail after the dash is unchanged.

## [19.0.1.25.0] - 2026-09-30

Odoo 20 support. Shared, version-tolerant code on trunk; the `20.0` release
branch only swaps data files (see docs/dev/multi-version-port-plan.md).

### Added
- **Scoped API keys on Odoo 20.** Odoo 20 merged `ir.model.access` and
  `ir.rule` into one `ir.access` model. `models/ir_access.py` adds the role
  id to the access-cache key, keeps the role-specific error message and the
  scoped `ir.model` list for the MCP `list_models` tool. Verified end to end
  on a live Odoo 20 server over `/json/2` and legacy `/jsonrpc`.
- `security/ir.access.csv` in all three addons (loaded on the 20.0 branch).

### Fixed
- Audit log line view: Odoo 20 replaced `_table_query` with `_table_sql`;
  without it the fresh install failed on "has no table".
- User roles: the Access Rights / Record Rules buttons read `ir.access` on
  Odoo 20.
- API Keys help banner crashed the list view on Odoo 20 (Owl 3 needs
  `this.props` in templates).
- The audit HTTP request/session fallback now asks OCA's implementation
  first, so a bound request is always handled there.

## [19.0.1.24.0] - 2026-09-21

Four defects reported by Pressure Control Solutions from an Odoo 17
staging database. All four reproduced on 19.0, so they are fixed here
first. Issues #26, #27, #28, #29.

### Fixed
- **Revoking an API key broke the audit log.**
  `auditlog.http.request.x_api_key_id` declared `ondelete="set null"`, but
  core defines `res.users.apikeys` with `_auto = False` and builds that
  table by hand, so no foreign key exists and the rule never fired. A
  revoked key left the column pointing at a deleted row, and every view
  rendering it raised `MissingError`. The key's id and description are now
  snapshotted as plain data (`x_api_key_ref`, `x_api_key_name`) at write
  time, on `auditlog.http.request` and on `auditlog.log`, and the views
  show those instead. Domains keep using the many2one -- a domain never
  reads the target row. No backfill: rows logged before this version show
  a blank key rather than crashing.
- **Unlinking a role line wiped every group on the user and set
  `share = True`.** `role_line_ids.unlink()` calls
  `set_groups_from_roles(force=True)`, and `force` bypassed the "no role
  lines -> leave the groups alone" guard. The guard now holds
  unconditionally; users that still carry role lines are recomputed as
  before. Consequence, and the one the reporter asked for: removing the
  last role line no longer withdraws the groups that role granted.
- **The role form button raised `ValueError`.**
  `res_groups.action_view_roles()` still referenced
  `base_user_role.view_res_users_role_form`, a prefix that stopped
  existing when the OCA module was vendored in v1.2.0.

### Changed
- **Role-to-user assignment is no longer exposed in the UI.** Assigning a
  role to a user replaces that employee's groups with the role's closure
  -- documented OCA behaviour, but not what this module promises. The
  "User Roles" page on the user form, the "Users" page on the role form
  and the wizard's "Assign to user" option are gone. Model fields are
  untouched, so existing role lines keep working. A role here scopes an
  API key (`res_users_apikeys.x_role_id`).

## [19.0.1.23.2] - 2026-09-21

### Fixed
- **Help links pointed at the retired `pantalytics.odoo.com` (HTTP 402).**
  Our Odoo moved to `odoo.pantalytics.com`; article ids came along, so only
  the domain changed.

## [19.0.1.23.0] - 2026-09-15

### Fixed
- **Record rules were intersected with the user's own groups, not the
  role's, on Odoo 18.** `ir.rule._compute_domain` reads
  `self.env.user.groups_id` below Odoo 19 (19 reads `all_group_ids`, which
  this module narrows). Rules bound to the user's non-role groups were
  dropped from the domain, so a narrowed key saw *more* rows than its role
  allowed. `_mcp_compute_domain_narrowed` closes it for < 19. Found while
  fixing the same layer on Odoo 17 (17.0.1.21.0).
- **`_get_allowed_models` used `env.execute_query`**, which only exists
  from Odoo 18. Now `cr.execute`, which works on every supported version.
  No behaviour change on 19.
- **The API-key role subset check compared a closure against a raw
  assignment list.** `_mcp_excess_group_ids` closed the role's groups
  transitively but read only the groups explicitly ticked on the owner's
  form. A user holding `base.group_user` implicitly holds everything it
  implies, so a role implying that group was reported as granting more
  than its owner ("Technical Features") and refused. Both sides are now
  compared as effective group sets.

### Added
- Odoo 17 support in the shared source: `_get_group_ids` fallback,
  `_has_group`, `ir.rule._get_rules` and the `res.users.check` classmethod
  are overridden below Odoo 18, where core has no group-resolution seam.
  Inert on 18 and 19.
- `tests/test_role_narrowing.py` — narrowing tests that ask Odoo the
  questions Odoo asks itself during a real RPC call (allowed models, group
  membership, which rows come back), instead of calling this module's own
  methods and asserting on their return values.
- [docs/dev/odoo-17-narrowing.md](docs/dev/odoo-17-narrowing.md) — the
  per-version seam table and what to re-check on a major upgrade.

### Changed
- CI runs on the `17.0` and `18.0` branches as well, derives the Odoo
  series from the manifest version instead of hard-coding `19.0`, and
  invokes `odoo-bin` rather than `python -m odoo` (which put the CWD first
  on `sys.path`, where a directory named `odoo/` shadowed the package).
  The trunk job still renders as "Odoo 19 module tests", so existing
  branch protection keeps matching.

## [19.0.1.20.5] - 2026-09-08

### Fixed
- **User form crashed (`UndefinedColumn: auth_totp_device.x_role_id`)
  when 2FA is in use.** `auth_totp.device` inherits `res.users.apikeys`
  by prototype inheritance, so Odoo copies this module's `x_role_id`,
  `x_state`, `x_last_used` and `x_use_count` fields onto its own
  `auth_totp_device` table. Our `init()` hard-coded `res_users_apikeys`
  as the target table, so those columns were never created on
  `auth_totp_device`; reading a user's trusted TOTP devices (e.g. while
  granting another user MCP Pro admin rights) then raised
  `psycopg2.errors.UndefinedColumn`. `init()` now keys every DDL
  statement on `self._table`, so the columns are provisioned on both
  tables. Existing databases are healed on upgrade — no manual migration
  needed. Reported by Mil Cuyvers (DCBO Open Solutions).
- **Install aborted on databases with a pre-existing `auditlog` rule.**
  `post_init_hook` seeds a draft `auditlog.rule` per AI-target model, but
  `auditlog.rule` enforces `unique(model_id)` (one rule per model). The
  hook only skipped a model when a rule with *our* exact name already
  existed, so a database that already had an audit rule on that model
  under a different name (e.g. migrated from a pre-existing OCA
  `auditlog` install) hit the constraint and the whole install failed.
  The hook now skips a model when *any* rule already exists for it,
  leaving the operator's rule untouched. Also reported by Mil Cuyvers.

## [19.0.1.20.3] - 2026-08-14

### Fixed
- **Full-log audit rules could roll back a whole transaction.**
  Confirming a sales order that creates a project (with a document
  folder) and a delivery in one transaction failed with
  `AssertionError: Could not find all values of ir.attachment(N,) to
  flush them`. A `log_type = full` rule snapshots every audited field
  of the new record; that set included `stock.picking.signature`, a
  `fields.Image` and therefore attachment-backed. Reading it is not a
  column read — `Binary.read` resolves the value through
  `ir.attachment.search_fetch`, and a search flushes the model it
  searches. With a deferred `ir.attachment.res_id` write still open
  from `documents_project`, that flush could not find the pending
  value in the cache and the transaction rolled back.
  `auditlog.rule.get_auditlog_fields` now drops binary fields, so the
  audit path never touches `ir.attachment`. One override covers
  `create_full`, `write_full` and `unlink_full`, which share that
  method. As a side effect file contents no longer land in
  `auditlog_log_line`.
  The rule's `fields_to_exclude_ids` does not help here — it is applied
  in `create_logs`, after the values have already been read.
  Reported by Daniël Roos (Roos AI) against Odoo 19 / odoo.sh.
  Upstream OCA `auditlog` has no equivalent filter yet; this override
  can be dropped once it does.
## [19.0.1.20.2] - 2026-07-06

### Fixed
- **Audit-rule scope misfired for API keys on legacy RPC.** The scope
  filter (`auditlog.rule._mcp_should_log_request`) read the authenticating
  API-key id only from `request.session`. On the legacy `/jsonrpc` and
  `/xmlrpc` paths `borrow_request()` pops the werkzeug request, so that
  read returned nothing and the call was misclassified as a browser
  session — a `Only API key calls` rule silently dropped those writes and
  a `Only browser sessions` rule logged them by mistake. It now falls back
  to the `ir.http._dispatch` snapshot, the same fallback every other audit
  path already uses. Added regression tests for the legacy path.

### Changed
- **Internal:** the shared "request session, else `_dispatch` snapshot"
  lookup for the authenticating API-key id is now a single helper,
  `ir_http.current_request_api_key_id()`, used by both
  `auditlog.http.request.create` and the audit-rule scope filter. No
  behaviour change; removes the duplication that let the bug above slip in.

## [19.0.1.20.1] - 2026-07-06

### Fixed
- **API-key wizard crashed on non-English instances.** The Role dropdown
  inherit anchored on the parent heading's *text*
  (`//h3[contains(., 'Give a duration')]`). Odoo applies view inheritance
  against the translated arch, so on a Dutch (or any non-English) instance
  the literal English text was absent and combining the
  `res.users.apikeys.description` view raised
  `Element '<xpath .../>' cannot be found in the parent view` — the
  "New API Key" wizard would not open at all. The xpath now anchors
  structurally on the heading preceding the `duration` field
  (`//field[@name='duration']/preceding-sibling::h3[1]`), which is
  language-independent and robust to other modules adding headings.
  Added a regression test that combines the wizard view under a translated
  `nl_NL` heading.

## [19.0.1.3.0] - 2026-05-20

### Added
- **Link audit log entries to the API key that produced them.**
  `auditlog.http.request` now has an `x_api_key_id` field, filled at
  request-ingest time from `request.session["x_mcp_api_key_id"]` (set
  by `pan_mcp_pro_governance`'s `res.users.apikeys` auth hook). A
  stored related field on `auditlog.log` exposes the key on every log
  row, so operators can answer "which API key made this change?"
  directly from the Logs list / form / search view. Empty for
  cookie-based browser sessions.

## [19.0.1.2.0] - 2026-05-20

### Changed
- **Rename bundled OCA modules to `pan_mcp_auditlog` and
  `pan_mcp_user_role`.** apps.odoo.com refuses to accept uploads under
  the canonical OCA names `auditlog` and `base_user_role` because they
  are already registered there for older Odoo series (17.0, 18.0) by
  OCA themselves, and OCA has not published a 19.0 version. The rename
  lets us publish the bundle without name conflicts. Python model
  names (`auditlog.rule`, `res.users.role`, …) are unchanged — only
  the module folder + manifest `name` field move.
- `pan_mcp_pro_governance/__manifest__.py` `depends` now lists
  `pan_mcp_auditlog` and `pan_mcp_user_role`.
- XML records inside the renamed bundles that referenced their own
  records with full module qualification (`ref('auditlog.x')` /
  `ref('base_user_role.x')`) updated to the new module prefix.
- `pan_mcp_pro_governance` XML group + action refs updated to the new
  module prefix.

### Added
- ADR-013: rename bundled OCA modules. Documents the apps.odoo.com
  name-uniqueness constraint discovered during publish + the
  coexistence trade-off with the OCA originals.

### Notes
- ADR-012 (bundle as sibling addons under OCA's original names)
  superseded by ADR-013.
- Customers already running OCA's official `auditlog` or
  `base_user_role` cannot install the Pantalytics bundle in the same
  database — see [`NOTICE.md`](NOTICE.md) for the two ways to
  resolve. Fresh installs ("Deploy on Odoo.sh") are unaffected.
- Listing version stamp bumped to v1.2.0.

## [19.0.1.0.0] - 2026-05-20

### Changed
- **v1.0 milestone.** Stable release of the scoped-API-keys + audit-log
  bundle. No code changes from v0.5.0 — version bump only, marking the
  module as production-ready for apps.odoo.com.
- Listing version stamp bumped to v1.0.0.

## [19.0.0.5.0] - 2026-05-20

### Changed
- **Vendor OCA dependencies into the repo.** OCA `auditlog`
  (`19.0.1.0.1`) and OCA `base_user_role` (`19.0.1.0.2`) are now
  bundled as sibling addons at the repository root. Customers
  installing via apps.odoo.com get all three modules in a single
  upload; customers who already have the OCA originals on their
  addons path can continue using those.
- `auditlog` and `base_user_role` restored to `__manifest__.py`
  `depends`. Runtime functionality returns to what v0.4.0 shipped.
- Listing version stamp bumped to v0.5.0.

### Added
- `NOTICE.md` at repo root — explicit attribution, origin URLs,
  copyright holders, licences, and a "how to refresh" procedure for
  the vendored folders.
- ADR-012: vendor OCA dependencies into the repo. Documents the
  apps.odoo.com publisher-portal behaviour that forced this choice,
  alternatives considered, and the operational policy that vendored
  folders are never edited locally.

### Notes
- Vendored folders are verbatim copies of the upstream OCA sources.
  No modifications. Refreshing on a new OCA release is wholesale
  folder replacement, never diff-patching.
- License compatibility: `pan_mcp_pro_governance` AGPL-3 +
  `auditlog` AGPL-3 + `base_user_role` LGPL-3. Combined distribution
  remains AGPL-3.

## [19.0.0.4.3] - 2026-05-20

### Changed
- **Diagnostic, step 2**: also removed `base_user_role` from `depends`.
  Step 1 (v0.4.2, dropping just `auditlog`) caused the publisher
  portal to shift its warning to `base_user_role` rather than accept
  the update — confirming that any single OCA dep blocks the
  listing refresh. With both removed, the manifest now has zero
  OCA dependencies; if the live page picks up the v0.4.3 stamp
  this revision, the hypothesis is fully proven and we move on to
  the vendor-in-repo plan.
- Version stamp updated in `static/description/index.html`.

## [19.0.0.4.2] - 2026-05-20

### Changed
- **Diagnostic**: removed `auditlog` from `depends` to test the hypothesis
  that apps.odoo.com's rescan is silently rejecting the v0.4 listing
  due to the unmet OCA dependency. Runtime is intentionally broken in
  this revision; expected to be restored to v0.4.x once the publisher
  portal accepts the updated listing.
- Added a visible version stamp at the bottom of `static/description
  /index.html` so the live apps.odoo.com page can be inspected for
  which revision is currently published.

## [19.0.0.4.1] - 2026-05-20

### Changed
- Version bump only. Triggers an apps.odoo.com rescan so the v0.4
  listing copy (rewritten manifest description, new screenshots,
  broader positioning) replaces the v0.1 content currently shown
  on the live store page.

## [19.0.0.4.0] - 2026-05-19

### Security

- Close the `/jsonrpc` narrowing bypass. The legacy endpoint runs
  `dispatch_rpc()` inside `borrow_request()` which pops the request
  from the local stack — writes to `request.session` during
  `_check_credentials` did not survive to subsequent ACL checks, so a
  narrow-role key got full user permissions through this route. Fixed
  by also stashing the matched role on a thread-local.
- Thread-local is cleared at the start of every request via
  `ir.http._dispatch`, preventing leakage to UI sessions on the same
  worker thread.

### Changed

- Narrow at the source: rewrote the narrowing layer so
  `res.users._get_group_ids` and `_compute_all_group_ids` are the
  single point of truth. Every Odoo path that asks "what groups does
  this user have?" now gets the role's groups when an API-key role is
  in scope. Removes the previous per-check overrides on `_has_group`
  and `ir.model.access.check`.
- Cache-bypass on `ir.model.access._get_allowed_models` (parent's
  ormcache key has no role component) when a role is active.
- `ir.rule._compute_domain` cache made role-aware by extending
  `_compute_domain_keys` with `_mcp_api_key_role_id`, so each (uid,
  role) gets a distinct cache entry.
- Manifest description rewritten to lead with scoped API keys as the
  primary value proposition. Agent identity moved to roadmap.
- `mcp.governance.agent.identity` menu hidden behind
  `base.group_no_one`; model and views stay in the codebase for
  developer-mode access and future surfacing in v0.5.

### Added

- ADR-011: one role per API key (Many2one), not many — least-privilege
  over OCA-style stacking.

## [19.0.0.3.0] - 2026-05-19

### Added

- Depend on OCA `base_user_role` 19.0 (`server-backend` repo).
- `res.users.apikeys` gains `x_role_id` (Many2one →
  `res.users.role`), `x_state` (active / suspended / revoked),
  `x_last_used`, `x_use_count`.
- API key creation wizard adds an optional Role dropdown, filtered to
  the roles assigned to the current user. Wizard's `make_key` stamps
  the role onto the freshly generated key row.
- `res.users.apikeys._check_credentials` override stashes the matched
  key id and (optional) role id on the request session.
- `res.users._has_group` override narrows menu/view-level group checks
  to the role's groups when an API-key role is in scope.

### Changed

- "API Key Ready" modal warning rewritten — "provides full access to
  your user account" was misleading once roles entered the picture.
  New text points at the role as the actual security boundary.
- API key wizard layout fixed: Role section now sits between the Name
  and Duration sections (xpath was off by one element).
- Role binding is *optional*: keys without a role behave like
  standard Odoo keys (full user permissions). This matches OCA
  `base_user_role`'s own posture for users.

### Documented

- ADR-005: Odoo per-user billing as a hard architectural constraint.
- ADR-006: per-API-key attribution via patched auth flow.
- ADR-007: `base_user_role` integration (superseded by 010 — promoted
  from optional to required).
- ADR-008: context-tagging fallback (superseded by 010).
- ADR-009: parallel scope system (superseded by 010 — pivoted to
  composing with OCA roles instead of inventing scope strings).
- ADR-010: API key bound to a single OCA user role.

## [19.0.0.2.0] - 2026-05-18

### Changed

- **License switch LGPL-3 → AGPL-3** (ADR-001). Required by the
  dependency on OCA `auditlog` (AGPL-3).
- Depend on OCA `auditlog` 19.0 (ADR-002). Our addon becomes a thin
  configuration layer + AI-agent UI skin on top.

### Removed

- `mcp.governance.audit.log` and `mcp.governance.api.call.log` models
  from v0.1 — never populated in production (ADR-003). Migration in
  `migrations/19.0.0.2.0/pre-migration.py` drops the empty tables on
  upgrade.

### Added

- `post_init_hook` (`hooks.py`) seeds draft `auditlog.rule` records
  for sale.order, res.partner, account.move, crm.lead,
  product.template, stock.picking — conditional on each model's
  owning module being installed.
- Smart-button "API Calls" on the agent identity form opens a
  filtered `auditlog.http.request` view for that agent's user.
- `group_mcp_governance_user` and `group_mcp_governance_manager` now
  imply `auditlog.group_auditlog_user` / `_manager` respectively.

### Verified

- End-to-end on production `pantalytics.odoo.com`: MCP call →
  `auditlog.log` row with linked `http_request_id` and `http_session_id`.

## [19.0.1.0.2] - 2026-05-08

### Changed
- Removed pricing tiers from the App Store listing and manifest
  description. The Odoo App Store frame is "free addon" - users
  discovering the SaaS register on pantalytics.com themselves.

## [19.0.1.0.1] - 2026-05-08

### Changed
- App Store listing flipped to lead with the AI-connector value
  proposition (Claude / ChatGPT / Gemini / Copilot / Mistral) and the
  hosted MCP Pro server, with governance positioned as the differentiator
  in the second half. Adds demo GIF, AI tool logos, and the three
  customer testimonials from the SaaS landing page.
- Manifest `summary` and `description` rewritten to match the funnel.
- Pre-commit `check-added-large-files` raised to 5MB to fit the demo GIF.

## [19.0.1.0.0] - 2026-05-08

### Security
- Audit and API call logs: removed `perm_create` from the module's
  Manager group. Rows can now only be inserted by `base.group_system`
  (the MCP server's technical user). Closes a hole where a UI Manager
  could inject false audit rows while `write()`/`unlink()` were already
  blocked.
- Pre-commit: added `gitleaks` secrets scan.

### Changed
- App Store description: removed external GitHub link to comply with
  reviewer guidelines (only `mailto:` and YouTube canonical anchors
  allowed).
- Group comments and README clarified: User/Manager are read-only on
  audit and API call logs; no record rules yet, both see all rows.

### Added
- Initial repo scaffold under module directory `pan_mcp_pro_governance/`
  (matches Pantalytics `pan_*` naming).
- `mcp.governance.agent.identity` model: AI agent as a first-class Odoo
  identity, distinct from `res.users`.
- `mcp.governance.audit.log` append-only log with agent identity link.
- Security groups `group_mcp_governance_user` and
  `group_mcp_governance_manager`.
- Top-level "Governance" menu.
