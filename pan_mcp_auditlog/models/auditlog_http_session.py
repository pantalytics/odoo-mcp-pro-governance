# Copyright 2015 ABF OSIELL <https://osiell.com>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from hashlib import sha256

from odoo import api, fields, models
from odoo.http import request


class AuditlogHTTPSession(models.Model):
    _name = "auditlog.http.session"
    _description = "Auditlog - HTTP User session log"
    _order = "create_date DESC"

    display_name = fields.Char("Name", compute="_compute_display_name", store=True)
    # A digest of the session id, never the id itself (nor a part of it): the id
    # is a credential, and everyone who reads the audit log reads this column.
    name = fields.Char("Session ID", index=True)
    user_id = fields.Many2one("res.users", string="User", index=True)
    http_request_ids = fields.One2many(
        "auditlog.http.request", "http_session_id", string="HTTP Requests"
    )

    @api.depends("create_date", "user_id")
    def _compute_display_name(self):
        for httpsession in self:
            create_date = (
                fields.Datetime.from_string(httpsession.create_date)
                or fields.Datetime.now()
            )
            tz_create_date = fields.Datetime.context_timestamp(httpsession, create_date)
            httpsession.display_name = "{} ({})".format(
                httpsession.user_id and httpsession.user_id.name or "?",
                fields.Datetime.to_string(tz_create_date),
            )

    @api.model
    def _session_digest(self, sid):
        """One-way digest of a session id, as stored in ``name``.

        Same id, same digest, so the requests of one session still group
        together. No salt needed: Odoo's session ids are random. The prefix
        tells a digest from a raw id, see ``_hash_raw_session_ids``.
        """
        return f"sha256:{sha256(sid.encode()).hexdigest()}"

    @api.autovacuum
    def _hash_raw_session_ids(self):
        """Replace the raw session ids that older versions stored.

        Called by the migration, and daily: during an upgrade the old code
        still runs and can add a raw id after the migration has passed.
        Leaves digests alone, so it can run any number of times.
        """
        self.env.cr.execute(
            """
            UPDATE auditlog_http_session
               SET name = 'sha256:' || encode(sha256(convert_to(name, 'UTF8')), 'hex')
             WHERE name !~ '^sha256:[0-9a-f]{64}$'
            """,
            log_exceptions=False,
        )
        self.invalidate_model(["name"])

    @api.model
    def current_http_session(self):
        """Create a log corresponding to the current HTTP user session, and
        returns its ID. This method can be called several times during the
        HTTP query/response cycle, it will only log the user session on the
        first call.
        If no HTTP user session is available, returns `False`.
        """
        if not request:
            return False
        httpsession = request.session
        if httpsession:
            name = self._session_digest(httpsession.sid)
            existing_session = self.search(
                [("name", "=", name), ("user_id", "=", request.env.uid)],
                limit=1,
            )
            if existing_session:
                return existing_session.id
            vals = {"name": name, "user_id": request.env.uid}
            return self.create(vals).id
        return False
