"""A key cannot move its owner's email, where the password reset link goes."""

from odoo.exceptions import AccessError
from odoo.tests.common import TransactionCase

from .. import compat
from ..models.res_users_apikeys import (
    clear_thread_api_key_role_id,
    set_thread_api_key_role_id,
)


class TestKeyOwnerEmail(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        groups = [
            cls.env.ref("base.group_user").id,
            cls.env.ref("base.group_partner_manager").id,
        ]
        cls.role = cls.env["res.users.role"].create(
            {"name": "MCP Contacts", "implied_ids": [(6, 0, groups)]}
        )
        cls.owner = cls.env["res.users"].create(
            {
                "name": "MCP Email Owner",
                "login": "mcp_email_owner",
                "email": "owner@example.com",
                compat.USER_GROUPS_FIELD: [(6, 0, groups)],
            }
        )
        cls.partner = cls.env["res.partner"].create({"name": "MCP Email Contact"})

    def setUp(self):
        super().setUp()
        self.addCleanup(self._clear_caches)
        self.addCleanup(clear_thread_api_key_role_id)
        set_thread_api_key_role_id(self.role.id)
        self._clear_caches()
        self.key_env = self.env(user=self.owner)

    def _clear_caches(self):
        if compat.ODOO_VERSION >= 20:
            self.env.transaction.invalidate_ormcache()
        else:
            self.env.registry.clear_cache()

    def _assert_refused(self, records, vals):
        with self.assertRaises(AccessError) as caught:
            records.write(vals)
        self.assertIn("password resets", str(caught.exception))
        self.env.invalidate_all()
        self.assertEqual(self.owner.email, "owner@example.com")

    def test_refused_on_the_user(self):
        self._assert_refused(self.owner.with_env(self.key_env), {"email": "other@example.com"})

    def test_refused_on_the_contact(self):
        own = self.owner.partner_id.with_env(self.key_env)
        self._assert_refused(own, {"email": "other@example.com"})
        self._assert_refused(own | self.partner.with_env(self.key_env), {"email": "o@example.com"})

    def test_refused_through_sudo(self):
        own = self.owner.partner_id
        self._assert_refused(own.with_env(self.key_env).sudo(), {"email": "other@example.com"})

    def test_the_rest_still_works(self):
        user = self.owner.with_env(self.key_env)
        user.write({"signature": "Changed by the key"})
        user.partner_id.write({"email": "owner@example.com", "city": "Utrecht"})
        self.partner.with_env(self.key_env).write({"email": "contact@example.com"})
        self.assertEqual(self.partner.email, "contact@example.com")

    def test_the_ui_session_is_untouched(self):
        clear_thread_api_key_role_id()
        self._clear_caches()
        self.owner.with_user(self.owner).write({"email": "new@example.com"})
        self.assertEqual(self.owner.email, "new@example.com")
