"""Narrow user's effective groups when an API key with a role authenticates.

When a request authenticates via an API-key bound to a role, *every*
Odoo permission path that ultimately asks "what groups does this user
have?" gets the role's groups, not the user's actual groups. The user
record in the database is unchanged.

This is implemented in two places that together cover all of Odoo's
permission machinery:

- ``_get_group_ids()`` — returns a tuple of group ids. Parent is
  ``@tools.ormcache('self.id')``-cached, so we override here to bypass
  the cache (and return the role's groups) when an API-key role is in
  scope. Consumers: ``_has_group``, ``ir.model.access._get_allowed_models``,
  ``ir.rule._get_rules``.

- ``_compute_all_group_ids`` — assigns the ``all_group_ids`` M2M field
  on ``res.users``. Used by ``ir.rule._compute_domain`` for the
  rule-group intersection filter. Without this override, record rules
  would still be evaluated against the user's full groups.

Both narrowing paths consult ``_get_api_key_role()``, which reads from
``request.session`` first (modern bearer auth, request on stack) and
falls back to a thread-local (legacy ``/jsonrpc`` path where the
request is popped during dispatch). UI sessions are unaffected because
``_get_api_key_role`` returns False when no API-key context is active.
"""

import contextlib
import logging
import string

from odoo import _, api, models
from odoo.exceptions import AccessDenied, AccessError
from odoo.http import request

from .. import compat
from .ir_http import set_audit_api_key_id
from .res_users_apikeys import clear_thread_api_key_role_id, set_thread_api_key_role_id

_logger = logging.getLogger(__name__)

# Models the MCP introspection tools (notably the server's ``list_models``
# tool, which does a ``search_read`` on ``ir.model``) must be able to read to
# enumerate the catalogue -- even for a scoped read-only role that holds none
# of the technical-model groups. They are granted for the access check only
# (``ir_model_access.py`` on 17-19, ``ir_access.py`` on 20+); the *rows* of
# ``ir.model`` are then scoped back to the role's own models by
# ``_mcp_ir_model_domain`` below, so this never widens what a key can read.
MCP_INTROSPECTION_MODELS = ("ir.model",)


def _mcp_looks_like_api_key(passwd):
    """True when `passwd` has the shape of an Odoo API key.

    Keys are `API_KEY_SIZE` random bytes rendered as hex. Checking the
    shape first means a normal password login never pays for the extra
    cursor in the Odoo 17 and 18 `check()` override.
    """
    if not passwd:
        return False
    from odoo.addons.base.models.res_users import API_KEY_SIZE

    return len(passwd) == API_KEY_SIZE * 2 and all(c in string.hexdigits for c in passwd)


class ResUsers(models.Model):
    _inherit = "res.users"

    @api.model
    @compat.ormcache("uid", "passwd")
    def _mcp_match_api_key(self, uid, passwd):
        """Id of the API key of user ``uid`` that ``passwd`` is, or False.

        Cached because the hash check is slow by design. Only the match is
        cached: a key's hash never changes, its state and role do.
        """
        if not passwd or not uid:
            return False
        from odoo.addons.base.models.res_users import (
            INDEX_SIZE,
            KEY_CRYPT_CONTEXT,
        )

        self.env.cr.execute(
            "SELECT id, key FROM res_users_apikeys WHERE user_id = %s AND index = %s",
            (uid, passwd[:INDEX_SIZE]),
        )
        for kid, hashed in self.env.cr.fetchall():
            if KEY_CRYPT_CONTEXT.verify(passwd, hashed):
                return kid
        return False

    @api.model
    def _mcp_resolve_api_key(self, uid, passwd):
        """Return ``(api_key_id, role_id)`` for the API key ``passwd``, or
        ``(False, False)`` when it is no API key but a password.

        Raises AccessDenied when the key is suspended, revoked, expired or
        deleted. Read from the database on every call, not from a cache: core
        caches the successful login, and clearing that cache reaches the other
        workers only after the commit, and not at all when the row changed
        outside the ORM. Costs one lookup on the primary key.
        """
        api_key_id = self._mcp_match_api_key(uid, passwd)
        if not api_key_id:
            return (False, False)
        query = "SELECT x_role_id FROM res_users_apikeys WHERE id = %s AND x_state = 'active'"
        if compat.ODOO_VERSION >= 18:
            # Odoo 17 API keys have no expiry.
            query += " AND (expiration_date IS NULL OR expiration_date >= now() at time zone 'utc')"
        self.env.cr.execute(query, (api_key_id,))
        row = self.env.cr.fetchone()
        if not row:
            _logger.warning(
                "MCP Pro Governance: API key id=%s is not active any more; denying request.",
                api_key_id,
            )
            raise AccessDenied()
        return (api_key_id, row[0] or False)

    @api.model
    def _mcp_apply_api_key(self, uid, passwd):
        """Set the audit key id and the role of this RPC call.

        Core caches the credential check, so on a cache hit our
        ``_check_credentials`` override, where both are normally set, does not
        run. The role is reset first: this thread may have served another key.
        """
        clear_thread_api_key_role_id()
        api_key_id, role_id = self._mcp_resolve_api_key(uid, passwd)
        if api_key_id:
            set_audit_api_key_id(api_key_id)
        if role_id:
            set_thread_api_key_role_id(role_id)

    @api.model
    def _check_uid_passwd(self, uid, passwd):
        """Override (19+; 17 and 18 have ``check`` below): check the API key's
        state and apply its role on every call. Parent is
        ``ormcache('uid', 'passwd')``, so on its own it keeps accepting a
        suspended key, and narrows a role-bound one on its first call only.
        """
        result = super()._check_uid_passwd(uid, passwd)
        self.sudo()._mcp_apply_api_key(uid, passwd)
        return result

    @api.model
    def _mcp_api_key_role_id(self):
        """Raw role id of the active API key for this request, or None.

        No database access, so it is cheap enough for the Odoo 20 access
        cache key (see ``ir_access.py``), which is computed on every check.
        """
        from .res_users_apikeys import get_thread_api_key_role_id

        role_id = None
        if request:
            role_id = request.session.get("x_mcp_api_key_role_id")
        return role_id or get_thread_api_key_role_id()

    @api.model
    def _get_api_key_role(self):
        """Return the active API-key role for this request, or False."""
        role_id = self._mcp_api_key_role_id()
        if not role_id:
            return False
        role = self.env["res.users.role"].sudo().browse(role_id)
        if not role.exists():
            return False
        return role

    @api.model
    def _mcp_api_key_owner(self):
        """The user the active API key belongs to, whoever ``env.user`` is now."""
        from .ir_http import current_request_api_key_id

        key = self.env["res.users.apikeys"].sudo().browse(current_request_api_key_id() or [])
        return key.exists().user_id or self.env.user.sudo()

    @api.model
    def _mcp_role_access_error(self, role, model, operation):
        """The access error for a role-bound key, pointing at the role.

        Core's message lists groups the key owner may well hold; the real fix
        is at the role layer.
        """
        operation_labels = {
            "read": _("read"),
            "write": _("write"),
            "create": _("create"),
            "unlink": _("delete"),
        }
        if operation != "read" and role.x_read_only:
            return AccessError(
                _(
                    "The API key you are using is bound to the role '%(role)s', "
                    "which is read only. It cannot %(operation)s records of "
                    "model '%(model)s'.\n\n"
                    "To fix: use an API key bound to a role that is not read only.",
                    role=role.display_name,
                    operation=operation_labels.get(operation, operation),
                    model=model,
                )
            )
        return AccessError(
            _(
                "The API key you are using is bound to the role '%(role)s', "
                "which does not allow %(operation)s on model '%(model)s'.\n\n"
                "To fix: either add the required groups to this role in "
                "MCP Pro → Roles, or use an API key bound to a broader role.",
                role=role.display_name,
                operation=operation_labels.get(operation, operation),
                model=model,
            )
        )

    def write(self, vals):
        """Refuse a read-only key on the owner's own user record too.

        Core lets a user write a few fields on their own record with
        ``sudo()``, which model access never sees.
        """
        if not self.env.su:
            role = self._get_api_key_role()
            if role and role.x_read_only:
                raise self._mcp_role_access_error(role, "res.users", "write")
        return super().write(vals)

    def _mcp_role_group_ids(self, role):
        """Transitive closure of res.groups for a role."""
        groups = role.group_id | role.implied_ids
        groups |= groups.mapped(compat.IMPLIED_FIELD)
        return groups

    def _get_group_ids(self):
        """Override: return role's groups (bypassing parent's ormcache)
        when this user is the active env user and an API-key role is set.

        Returning a fresh tuple from this method skips the parent's
        ``@tools.ormcache('self.id')`` because the cache lookup happens
        inside the parent implementation; we never call it for the
        narrowed case.

        On Odoo 17 there is no parent implementation at all (the method
        arrived in 18), so the un-narrowed branch falls back to a plain
        read of the user's groups. Our own overrides call this method on
        every version, so it has to answer on 17 too.
        """
        if self == self.env.user:
            role = self._get_api_key_role()
            if role:
                return tuple(self._mcp_role_group_ids(role).ids)
        if compat.ODOO_VERSION < 18:
            return tuple(compat.user_groups(self)._ids)
        return super()._get_group_ids()

    # ``all_group_ids`` and its compute are new in Odoo 19. On 18 the field
    # does not exist, so this override is omitted there — narrowing on 18
    # rides entirely on ``_get_group_ids`` plus the ir.model.access /
    # ir.rule overrides, which both read it. See compat.py.
    if compat.ODOO_VERSION >= 19:

        @api.depends("group_ids.all_implied_ids")
        def _compute_all_group_ids(self):
            """Override: narrow ``all_group_ids`` to the role's groups for
            the current env user when an API-key role is set. This is what
            ``ir.rule._compute_domain`` reads when filtering rules by group
            intersection.

            For other users in the recordset (e.g. admin inspecting another
            user) the parent computation applies.
            """
            active_role = self._get_api_key_role()
            env_user = self.env.user
            for user in self:
                if active_role and user == env_user:
                    user.all_group_ids = self._mcp_role_group_ids(active_role)
                else:
                    user.all_group_ids = user.group_ids.all_implied_ids

    def _mcp_ir_model_domain(self):
        """Record-rule domain scoping ``ir.model`` rows for the active key.

        Referenced from the global rule in
        ``security/mcp_scoped_model_list.xml`` on 17-19, and from the
        ``ir.model`` access-domain override in ``ir_access.py`` on 20+. For a role-bound API request
        it limits ``ir.model`` to the models the role may read, so the MCP
        ``list_models`` tool mirrors the role instead of leaking the whole
        catalogue (or, without the ACL grant in ``ir_model_access.py``,
        returning nothing). For every other request -- UI sessions, unscoped
        keys, sudo -- it returns an always-true domain, so ``ir.model`` stays
        fully visible and nothing else changes.

        The introspection models themselves (see ``MCP_INTROSPECTION_MODELS``)
        are excluded from the visible rows: they are granted for the ACL check
        only, and would just be noise in ``list_models``.
        """
        role = self._get_api_key_role()
        if not role:
            return [(1, "=", 1)]
        if compat.ODOO_VERSION >= 20:
            allowed = self.env["ir.access"]._mcp_readable_models()
        else:
            allowed = self.env["ir.model.access"]._get_allowed_models("read")
        allowed = allowed - frozenset(MCP_INTROSPECTION_MODELS)
        return [("model", "in", sorted(allowed))]

    # ------------------------------------------------------------------
    # Odoo 17 only — 17 has no group-resolution seam
    # ------------------------------------------------------------------
    # From Odoo 18 on, `ir.model.access._get_allowed_models`,
    # `ir.rule._get_rules` and `res.users._has_group` all resolve groups
    # through `_get_group_ids()`, so overriding that one method narrows
    # every permission path. Odoo 17 has no such method: each of those
    # call sites runs its own SQL against `res_groups_users_rel` keyed on
    # `uid`. Without the overrides below, a role-bound API key on 17 is
    # authenticated but never narrowed — the key keeps the owner's full
    # rights. See docs/dev/odoo-17-narrowing.md.
    if compat.ODOO_VERSION < 18:

        @api.model
        def _has_group(self, group_ext_id):
            """Answer group checks from the role's groups when one is active.

            Core's 17 implementation is `@ormcache('self._uid', ...)`; we
            return before calling it so the cache is never consulted for a
            narrowed request, exactly as `_get_group_ids` does.

            Like core, the subject is `self.env.user` — a `with_user()`
            check inside a narrowed request therefore answers for the role,
            not for that other user. Same shape as the `_get_group_ids`
            override on 18/19.
            """
            role = self._get_api_key_role()
            if not role:
                return super()._has_group(group_ext_id)
            group_id = self.env["ir.model.data"]._xmlid_to_res_id(
                group_ext_id, raise_if_not_found=False
            )
            return bool(group_id) and group_id in self.env.user._get_group_ids()

    # Odoo 17 and 18 authenticate RPC through this classmethod instead of
    # `_check_uid_passwd`.
    if compat.ODOO_VERSION < 19:

        @classmethod
        def check(cls, db, uid, passwd):
            """Same as the `_check_uid_passwd` override. The cursor is only
            opened for credentials shaped like an API key, so password logins
            stay on core's path."""
            result = super().check(db, uid, passwd)
            if _mcp_looks_like_api_key(passwd):
                with contextlib.closing(cls.pool.cursor()) as cr:
                    env = api.Environment(cr, api.SUPERUSER_ID, {})
                    env["res.users"]._mcp_apply_api_key(uid, passwd)
            else:
                clear_thread_api_key_role_id()
            return result
