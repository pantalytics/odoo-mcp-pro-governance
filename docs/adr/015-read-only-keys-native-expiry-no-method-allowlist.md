# ADR-015: Read-only roles, Odoo's own key expiry, no method allowlist yet

**Status:** Accepted (2026-12-21)

## Context

Issue #71: a customer wants to limit an AI connection to reading, to give a
key an end date, and to allow or forbid single methods (no `action_post`,
no `button_validate`).

## Decision

1. **Read-only preset: built.** `res.users.role.x_read_only`. A key bound to
   such a role keeps the role's read rights and gets no write, create or
   delete on any model. It is enforced at model access, where narrowing
   already lives: `ir.model.access._get_allowed_models` returns nothing for
   the non-read modes on 17-19, `base._access_domain` returns FALSE on 20.
   The flag does nothing for a user who holds the role in the UI. A seeded
   role "AI read-only" (Internal User, read only, `noupdate`) makes it one
   pick in the key wizard; ticking more groups on it widens what the key may
   *read*.
   Limit: code that writes as superuser inside a method the key may call
   (a `sudo()` in a business method) is not stopped by model access. That is
   the method-level question below.
2. **Key expiry: Odoo already does it.** Since Odoo 18, `res.users.apikeys`
   has `expiration_date`; the key wizard asks for a duration (persistent
   keys only for administrators, a maximum per group via
   `res.groups.api_key_duration`), core's `_check_credentials` refuses an
   expired key, and the `_gc_user_apikeys` cron deletes it (checked against
   odoo/odoo 19.0 `odoo/addons/base/models/res_users.py`). We build nothing;
   the MCP Pro API Keys list shows the date as "Expires", and a test pins that
   an expired key is still refused through our `_check_credentials` override.
   Odoo 17 has no expiry; the 17.0 branch drops the column.
3. **Method allowlist per key: declined for now.** One customer asked. It
   needs a design first: enforce at RPC dispatch inside Odoo (`call_kw`,
   `/json/2`, `/jsonrpc`, three entry points, and methods that call other
   methods) or in the MCP server (one place, but bypassed by anyone holding
   the key outside MCP). Read-only covers the common case ("may not post or
   validate anything") because those buttons write. Revisit when a second
   customer asks or a key needs writes without some buttons.

## Consequences

One new boolean on the role, one seeded role, no new model. The read-only
check runs before the role's group narrowing and before any cache.
