"""A changed audit rule has to reach every Odoo worker.

Confirming a rule patches the model classes of the worker that handled the
click. The other workers patch theirs when they reload the registry, and they
only do that when the transaction signals the change. On Odoo 20 the signal
was lost, so with several workers a confirmed rule logged part of the changes.
"""

from odoo.addons.pan_mcp_auditlog import compat
from odoo.tests.common import TransactionCase, tagged


# The signal is only sent once the registry is ready, so after the install.
@tagged("post_install", "-at_install")
class TestAuditlogRegistrySignal(TransactionCase):
    def setUp(self):
        super().setUp()
        self.rule = self.env["auditlog.rule"].create(
            {
                "name": "Registry signal test",
                "model_id": self.env.ref("base.model_res_groups").id,
                "log_write": True,
                "log_create": False,
                "log_unlink": False,
                "log_read": False,
                "log_export_data": False,
            },
        )

    def _signals(self, action):
        """Whether ``action`` marks the registry as changed, which is what
        Odoo tells the other workers when the transaction commits."""
        if compat.ODOO_VERSION >= 20:
            holder, name = self.env.transaction, "_registry_invalidated"
        else:
            holder, name = self.env.registry, "registry_invalidated"
        before = getattr(holder, name)
        setattr(holder, name, 0)
        try:
            action()
            return bool(getattr(holder, name))
        finally:
            setattr(holder, name, before)

    def test_confirming_a_rule_signals_the_other_workers(self):
        self.assertTrue(self._signals(self.rule.set_to_confirmed))

    def test_reverting_a_rule_signals_the_other_workers(self):
        self.rule.set_to_confirmed()
        self.assertTrue(self._signals(self.rule.set_to_draft))
