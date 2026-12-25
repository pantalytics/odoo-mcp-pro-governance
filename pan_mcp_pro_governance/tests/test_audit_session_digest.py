"""The audit log never stores a session id, on the legacy RPC path either."""

from unittest import mock

from odoo.tests.common import TransactionCase

from ..models import auditlog_http_session, ir_http

SID = "Zk3v9QxLr7TnB2mWc8YpHs5dFg1jKa6e" * 2


class TestAuditSessionDigest(TransactionCase):
    def _current_session(self, sid):
        """The row for an RPC call whose request was popped off the stack."""
        self.addCleanup(ir_http._clear_audit_locals)
        ir_http._clear_audit_locals()
        ir_http._audit_local.snapshot = {"session_sid": sid, "uid": self.env.uid}
        with mock.patch.object(auditlog_http_session, "request", None):
            session_id = self.env["auditlog.http.session"].current_http_session()
        return self.env["auditlog.http.session"].browse(session_id)

    def test_snapshot_path_stores_a_digest(self):
        session = self._current_session(SID)
        self.assertTrue(session.name)
        self.assertNotIn(SID[:8], session.name)
        self.assertNotIn(SID[:8], session.display_name)

    def test_requests_of_one_session_share_a_row(self):
        session = self._current_session(SID)
        self.assertEqual(self._current_session(SID), session)
        self.assertNotEqual(self._current_session(SID[::-1]), session)
