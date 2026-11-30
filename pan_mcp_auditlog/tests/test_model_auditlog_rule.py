# Copyright 2026 Opener B.V. <https://opener.amsterdam>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from odoo.exceptions import UserError

from odoo.addons.base.tests.common import BaseCommon


class TestModelAuditlogRule(BaseCommon):
    # Odoo 20's BaseCommon runs as an independent test user with these groups
    # (earlier versions ignore the attribute and run as admin). Rules touch
    # window actions and ir.actions.todo, so it needs Settings rights.
    _test_user_groups = ("base.group_user", "base.group_system")

    def test_model_required(self):
        """Model is required, but not as a field property."""
        model_id = self.env.ref("base.model_res_groups").id
        # Test create
        with self.assertRaisesRegex(
            UserError,
            "No model defined to create line",
        ):
            with self.env.cr.savepoint():
                self.env["auditlog.rule"].create(
                    {
                        "name": "Test rule",
                    },
                )
        rule = self.env["auditlog.rule"].create(
            {
                "name": "Test rule",
                "model_id": model_id,
            },
        )
        # Test write
        with self.assertRaisesRegex(
            UserError,
            "'model_id' cannot be empty",
        ):
            with self.env.cr.savepoint():
                rule.model_id = False

    def test_revert_methods_marker_missing(self):
        """Reverting a confirmed rule must not crash if the marker attribute
        was dropped from the dynamic model class (e.g. after a registry rebuild)
        while the patched method itself still carries its ``.origin``.
        Regression: AttributeError on delattr in _revert_methods.
        """
        model_id = self.env.ref("base.model_res_groups").id
        rule = self.env["auditlog.rule"].create(
            {"name": "Marker drop", "model_id": model_id, "log_write": True}
        )
        rule.set_to_confirmed()
        groups_cls = type(self.env["res.groups"])
        self.assertTrue(hasattr(groups_cls.write, "origin"))
        self.assertIn("auditlog_ruled_write", groups_cls.__dict__)
        # Simulate the out-of-sync state: marker gone, patched method stays.
        delattr(groups_cls, "auditlog_ruled_write")
        # Without the guard this raises AttributeError.
        rule.set_to_draft()
        self.assertFalse(hasattr(groups_cls.write, "origin"))

    def test_revert_leaves_the_class_as_it_found_it(self):
        """Reverting a rule must not pin the method that resolved at patch
        time onto the model class: later modules' overrides of ``write``
        (mail, the role sync) would be shadowed for the rest of the process
        (#59). The class's own ``__dict__`` is back to what it was.
        """
        users_cls = type(self.env["res.users"])
        rule = self.env["auditlog.rule"].create(
            {
                "name": "Revert restores",
                "model_id": self.env.ref("base.model_res_users").id,
                "log_write": True,
            }
        )
        rule.set_to_confirmed()
        self.assertTrue(hasattr(users_cls.__dict__.get("write"), "origin"))
        rule.set_to_draft()
        # The registry class defines no write of its own: it resolves through
        # the bases, so every module's override is in the chain again.
        self.assertNotIn("write", users_cls.__dict__)
        self.assertFalse(hasattr(self.env["res.users"].write, "origin"))
