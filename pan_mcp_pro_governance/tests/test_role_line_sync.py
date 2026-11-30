"""A role line created or changed on its own syncs its user's groups (#60).

Through the user form a line rides on `res.users.write`, which runs the
sync. Through the API (`res.users.role.line.create`), an import or the
role's Users list it did not: the user's groups only followed at the next
user write or the 3-hourly cron.
"""

from odoo.tests.common import TransactionCase

from .. import compat


class TestRoleLineSync(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_user = cls.env.ref("base.group_user")
        cls.group_partner_manager = cls.env.ref("base.group_partner_manager")
        cls.Role = cls.env["res.users.role"]
        cls.Line = cls.env["res.users.role.line"]
        cls.role_a = cls.Role.create(
            {"name": "MCP Line Sync A", "implied_ids": [(6, 0, [cls.group_user.id])]}
        )
        cls.role_b = cls.Role.create(
            {
                "name": "MCP Line Sync B",
                "implied_ids": [(6, 0, [cls.group_user.id, cls.group_partner_manager.id])],
            }
        )
        cls.user = cls.env["res.users"].create(
            {
                "name": "mcp_line_sync",
                "login": "mcp_line_sync",
                "role_line_ids": [(0, 0, {"role_id": cls.role_a.id})],
            }
        )

    def _groups(self):
        self.user.invalidate_recordset()
        return compat.user_groups(self.user)

    def test_creating_a_line_syncs_the_user(self):
        self.assertNotIn(self.group_partner_manager, self._groups(), "precondition")
        self.Line.create({"user_id": self.user.id, "role_id": self.role_b.id})
        self.assertIn(self.group_partner_manager, self._groups())

    def test_changing_a_line_syncs_the_user(self):
        line = self.user.role_line_ids
        line.write({"role_id": self.role_b.id})
        self.assertIn(self.group_partner_manager, self._groups())
        line.write({"role_id": self.role_a.id})
        self.assertNotIn(self.group_partner_manager, self._groups())

    def test_a_user_write_still_syncs_after_auditlog_ran(self):
        """The role sync runs on a plain user write in the full three-module
        run too, where the auditlog tests patch and revert res.users (#59)."""
        self.Line.create({"user_id": self.user.id, "role_id": self.role_b.id})
        # Hand the user a group outside its roles; the write's sync drops it.
        settings = self.env.ref("base.group_erp_manager")
        self.user.write({compat.USER_GROUPS_FIELD: [(4, settings.id)]})
        self.assertNotIn(settings, self._groups())
