"""Replace the raw session ids in ``auditlog_http_session.name`` by a digest.

The only column that held them: ``display_name`` is user and date, and logs,
requests and the log line view refer to the session by its row id.
"""

import logging

import psycopg2

from odoo.api import SUPERUSER_ID, Environment

_logger = logging.getLogger(__name__)


def migrate(cr, version):
    if not version:
        return
    env = Environment(cr, SUPERUSER_ID, {})
    try:
        with cr.savepoint(flush=False):
            env["auditlog.http.session"]._hash_raw_session_ids()
    except psycopg2.errors.SerializationFailure:
        # The old service still runs during an upgrade and its cleanup cron
        # may delete these rows. Do not abort the upgrade over it.
        _logger.warning(
            "Audit log sessions changed during the upgrade; the daily autovacuum "
            "replaces their raw session ids instead."
        )
