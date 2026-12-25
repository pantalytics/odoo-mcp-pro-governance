"""What happens to an API key is in force on its next RPC call.

Core caches a successful RPC login per (uid, password). These tests call the
real ``/jsonrpc`` endpoint, so every second call is served from that cache.
"""

import datetime
import json
from unittest import mock

from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger

from .. import compat

ACCESS_DENIED = "odoo.exceptions.AccessDenied"
ACCESS_ERROR = "odoo.exceptions.AccessError"
RAW_KEY_NAME = "rpc state key"


@tagged("post_install", "-at_install")
class TestApiKeyRpcState(HttpCase):
    def setUp(self):
        super().setUp()
        group_user = self.env.ref("base.group_user")
        self.role = self.env["res.users.role"].create(
            {"name": "MCP RPC State Role", "implied_ids": [(6, 0, group_user.ids)]}
        )
        groups = group_user | self.env.ref("base.group_system") | self.role.group_id
        # An administrator, so a lost role shows as access to ir.cron. Holds the
        # role's own group too: the 20.0 branch counts it in the subset check.
        self.user = self.env["res.users"].create(
            {
                "name": "MCP RPC Owner",
                "login": "mcp_rpc_owner",
                "password": "mcp_rpc_owner_password",
                compat.USER_GROUPS_FIELD: [(6, 0, groups.ids)],
            }
        )
        ApiKey = self.env["res.users.apikeys"].sudo()
        args = ["rpc", RAW_KEY_NAME]
        if compat.ODOO_VERSION >= 18:
            args.append(datetime.datetime.now() + datetime.timedelta(days=1))
        self.raw_key = ApiKey.with_user(self.user)._generate(*args)
        self.key = ApiKey.search([("user_id", "=", self.user.id), ("name", "=", RAW_KEY_NAME)])
        self.assertEqual(len(self.key), 1)

    def _rpc_error(self, password=None, model="res.partner", method="search_count", args=([],)):
        """Error name of a call over /jsonrpc, None on success."""
        self.env.flush_all()
        params = [self.env.cr.dbname, self.user.id, password or self.raw_key]
        params += [model, method, list(args)]
        with mute_logger("odoo.http"):
            response = self.url_open(
                "/jsonrpc",
                data=json.dumps(
                    {
                        "jsonrpc": "2.0",
                        "method": "call",
                        "params": {"service": "object", "method": "execute_kw", "args": params},
                    }
                ),
                headers={"Content-Type": "application/json"},
            )
        response.raise_for_status()
        return response.json().get("error", {}).get("data", {}).get("name")

    def _update_by_sql(self, assignment):
        """Change the key without the ORM, so no cache is cleared: the same
        thing another worker sees before it learned of the change."""
        self.env.cr.execute(
            f"UPDATE res_users_apikeys SET {assignment} WHERE id = %s", (self.key.id,)
        )

    def test_suspended_and_revoked_key_is_refused(self):
        for state in ("suspended", "revoked"):
            with self.subTest(state=state):
                self.key.x_state = "active"
                self.assertIsNone(self._rpc_error())
                self.key.x_state = state
                self.assertEqual(self._rpc_error(), ACCESS_DENIED)

    def test_reactivated_key_works_again(self):
        self.key.x_state = "suspended"
        self.assertEqual(self._rpc_error(), ACCESS_DENIED)
        self.key.x_state = "active"
        self.assertIsNone(self._rpc_error())

    def test_suspended_key_is_refused_with_the_login_still_cached(self):
        self.assertIsNone(self._rpc_error())
        self._update_by_sql("x_state = 'suspended'")
        self.assertEqual(self._rpc_error(), ACCESS_DENIED)

    def test_deleted_key_is_refused(self):
        self.assertIsNone(self._rpc_error())
        self.key.unlink()
        self.assertEqual(self._rpc_error(), ACCESS_DENIED)

    def test_expired_key_is_refused_with_the_login_still_cached(self):
        if compat.ODOO_VERSION < 18:
            self.skipTest("Odoo 17 API keys have no expiry")
        self.assertIsNone(self._rpc_error())
        self._update_by_sql("expiration_date = now() at time zone 'utc' - interval '1 hour'")
        self.assertEqual(self._rpc_error(), ACCESS_DENIED)

    def test_role_change_applies_to_the_next_call(self):
        self.assertIsNone(self._rpc_error(model="ir.cron"))
        self.key.x_role_id = self.role
        self.assertEqual(self._rpc_error(model="ir.cron"), ACCESS_ERROR)
        self.key.x_role_id = False
        self.assertIsNone(self._rpc_error(model="ir.cron"))

    def test_role_change_applies_with_the_login_still_cached(self):
        self.assertIsNone(self._rpc_error(model="ir.cron"))
        self._update_by_sql(f"x_role_id = {self.role.id}")
        self.assertEqual(self._rpc_error(model="ir.cron"), ACCESS_ERROR)

    def test_role_narrows_every_call(self):
        self.key.x_role_id = self.role
        for call in ("first", "cached"):
            with self.subTest(call=call):
                self.assertEqual(self._rpc_error(model="ir.cron"), ACCESS_ERROR)

    def test_key_cannot_change_its_owners_email(self):
        """Not on the user, the contact, or as a contact under a parent, which
        core writes as the superuser. Cached login included: it is the second
        call on this key."""
        self.role.implied_ids |= self.env.ref("base.group_partner_manager")
        self.user.write(
            {
                "email": "owner@example.com",
                compat.USER_GROUPS_FIELD: [(4, self.env.ref("base.group_partner_manager").id)],
            }
        )
        self.key.x_role_id = self.role
        parent = self.env["res.partner"].create({"name": "MCP Parent"})
        own = self.user.partner_id
        vals = {"email": "other@example.com"}
        calls = [
            ("res.users", [self.user.id], vals),
            ("res.partner", [own.id], vals),
            ("res.partner", [parent.id], {"child_ids": [(1, own.id, vals)]}),
            ("res.partner", [parent.id], {"child_ids": [(4, own.id), (1, own.id, vals)]}),
        ]
        for model, ids, values in calls:
            with self.subTest(model=model, values=values):
                self.assertEqual(
                    self._rpc_error(model=model, method="write", args=(ids, values)), ACCESS_ERROR
                )
                self.env.invalidate_all()
                self.assertEqual(self.user.email, "owner@example.com")
        self.assertIsNone(
            self._rpc_error(model="res.partner", method="write", args=([parent.id], vals))
        )

    def test_key_cannot_change_its_owners_email_over_json2(self):
        if compat.ODOO_VERSION < 19:
            self.skipTest("/json/2 arrived in Odoo 19")
        self.user.email = "owner@example.com"
        self.key.x_role_id = self.role
        self.env.flush_all()
        with mute_logger("odoo.http"):
            response = self.url_open(
                "/json/2/res.users/write",
                data=json.dumps({"ids": self.user.ids, "vals": {"email": "other@example.com"}}),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {self.raw_key}",
                    "X-Odoo-Database": self.env.cr.dbname,
                },
            )
        self.assertEqual(response.status_code, 403)
        self.assertIn("password resets", response.text)
        self.env.invalidate_all()
        self.assertEqual(self.user.email, "owner@example.com")

    def test_password_login_is_untouched(self):
        """Also for a password that has the shape of an API key."""
        self.key.x_state = "revoked"
        for password in ("mcp_rpc_owner_password", "0123456789abcdef" * 2 + "01234567"):
            with self.subTest(password=password):
                self.user.password = password
                self.assertIsNone(self._rpc_error(password))
                self.assertIsNone(self._rpc_error(password))

    def test_state_and_role_writes_clear_the_cached_logins(self):
        with mock.patch.object(compat, "clear_ormcache") as clear:
            self.key.sudo().write({"name": "renamed"})
            clear.assert_not_called()
            self.key.x_state = "suspended"
            self.assertEqual(clear.call_count, 1)
            self.key.x_role_id = self.role
            self.assertEqual(clear.call_count, 2)
            self.key.unlink()
            self.assertEqual(clear.call_count, 3)
