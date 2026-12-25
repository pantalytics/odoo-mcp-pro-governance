"""The read-only preset (#71): a key bound to a read-only role reads, never writes.

Same approach as test_role_narrowing.py: set up a narrowed request, then let
Odoo's own access machinery answer, on real records.
"""

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase

from .. import compat
from ..models.res_users_apikeys import (
    clear_thread_api_key_role_id,
    set_thread_api_key_role_id,
)


class TestRoleReadOnly(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_user = cls.env.ref("base.group_user")
        # Internal User only reads contacts; Contact Creation may write them.
        cls.group_contacts = cls.env.ref("base.group_partner_manager")
        groups = [cls.group_user.id, cls.group_contacts.id]
        cls.preset = cls.env.ref("pan_mcp_pro_governance.role_mcp_read_only")
        # The preset with a group added that writes contacts, the way an
        # operator widens what the key may read. Read only must still hold.
        cls.read_only = cls.env["res.users.role"].create(
            {"name": "MCP Read-only Wide", "x_read_only": True, "implied_ids": [(6, 0, groups)]}
        )
        # The same groups without the flag: proves the flag, not the groups,
        # is what refuses the write.
        cls.writable = cls.env["res.users.role"].create(
            {"name": "MCP Writable Twin", "implied_ids": [(6, 0, groups)]}
        )
        cls.user = cls.env["res.users"].create(
            {
                "name": "MCP Read-only Owner",
                "login": "mcp_read_only_owner",
                compat.USER_GROUPS_FIELD: [(6, 0, groups)],
            }
        )
        cls.partner = cls.env["res.partner"].create({"name": "MCP Read-only Partner"})

    def setUp(self):
        super().setUp()
        self.addCleanup(clear_thread_api_key_role_id)
        self.addCleanup(self._clear_caches)

    def _clear_caches(self):
        if compat.ODOO_VERSION >= 20:
            self.env.transaction.invalidate_ormcache()
        else:
            self.env.registry.clear_cache()

    def _env_for(self, role):
        set_thread_api_key_role_id(role.id)
        self._clear_caches()
        return self.env(user=self.user)

    def test_preset_is_seeded_read_only(self):
        self.assertTrue(self.preset.x_read_only)
        self.assertFalse(self.writable.x_read_only)

    def test_preset_is_offered_to_an_internal_user(self):
        """One click: the preset shows in the key wizard of any internal user."""
        self.assertFalse(self.preset._mcp_excess_group_ids(self.user))

    def test_read_is_allowed(self):
        for role in (self.preset, self.read_only):
            partner = self.partner.with_env(self._env_for(role))
            self.assertEqual(partner.read(["name"])[0]["name"], "MCP Read-only Partner")
            self.assertTrue(partner.search_count([("id", "=", self.partner.id)]))

    def test_write_create_unlink_are_refused(self):
        env = self._env_for(self.read_only)
        partner = self.partner.with_env(env)
        with self.assertRaises(AccessError) as caught:
            partner.write({"name": "Changed by AI"})
        self.assertIn("read only", str(caught.exception))
        with self.assertRaises(AccessError):
            env["res.partner"].create({"name": "Made by AI"})
        with self.assertRaises(AccessError):
            partner.unlink()
        self.assertEqual(self.partner.name, "MCP Read-only Partner")

    def test_own_user_record_is_refused(self):
        """Core writes these fields on one's own record with sudo()."""
        env = self._env_for(self.read_only)
        user = self.user.with_env(env)
        for vals in ({"email": "other@example.com"}, {"signature": "x"}, {"tz": "UTC"}):
            with self.assertRaises(AccessError) as caught:
                user.write(vals)
            self.assertIn("read only", str(caught.exception))

    def test_same_groups_without_the_flag_can_write(self):
        partner = self.partner.with_env(self._env_for(self.writable))
        partner.write({"name": "Changed by twin"})
        self.assertEqual(self.partner.name, "Changed by twin")

    def test_flag_does_not_touch_the_ui_session(self):
        """No API-key role in scope: the owner writes as usual."""
        clear_thread_api_key_role_id()
        self._clear_caches()
        self.partner.with_user(self.user).write({"name": "Changed in the UI"})
        self.assertEqual(self.partner.name, "Changed in the UI")
