"""Role-form UX helpers.

Odoo core's ``_check_at_least_one_administrator`` already guarantees at
least one active user holds ``base.group_system``, which implies
``base.group_erp_manager`` — the right to manage roles. A separate
lockout guard at this layer would be redundant and produced false
positives (toggling unrelated fields on a role tripped it because the
admin's group_erp_manager came from implication, not direct
assignment, and the guard searched ``group_ids`` instead of
``all_group_ids``).
"""

from odoo import api, fields, models

from .. import compat


class ResUsersRole(models.Model):
    _inherit = "res.users.role"

    # The ``res_user_group_ids`` access-rights widget and
    # ``_get_view_group_hierarchy`` are new in Odoo 19. On 18 the role form
    # falls back to the OCA default (flat many2many_tags), so this field and
    # its compute are only declared on >= 19. See compat.py and the
    # version-gated role view.
    if compat.ODOO_VERSION >= 19:
        # On a *new* role record the inherited `view_group_hierarchy`
        # compute on res.groups does not run (no associated group_id
        # exists until save). The standard `res_user_group_ids` widget
        # then crashes on `Object.values(undefined)`. Redeclare the field
        # locally with a compute that always returns the global hierarchy,
        # which is correct for both new and existing roles since the
        # hierarchy is identical for every record.
        view_group_hierarchy = fields.Json(
            compute="_compute_view_group_hierarchy",
            store=False,
            copy=False,
        )

        def _compute_view_group_hierarchy(self):
            hierarchy = self.env["res.groups"]._get_view_group_hierarchy()
            for record in self:
                record.view_group_hierarchy = hierarchy

    # Read-only preset (#71). Only acts on API keys bound to this role: the
    # key keeps the role's read rights and loses every write, create and
    # delete, at the model-access layer (ir_model_access.py on 17-19,
    # ir_access.py on 20). Users who hold the role in the UI are unaffected.
    # The column is created in a pre-migration (19.0.1.27.0). `prefetch=False`
    # keeps roles readable between new code and the upgrade; otherwise the host
    # can skip the upgrade and leave the column missing.
    x_read_only = fields.Boolean(
        string="Read only",
        default=False,
        prefetch=False,
        help="API keys bound to this role can read what the role reads, "
        "and cannot create, change or delete anything.",
    )

    # Smart button on the role form: how many API keys are scoped to it.
    # `res.users.apikeys` is `_auto = False` with no foreign key, so this is
    # a plain search, not a One2many.
    x_apikey_count = fields.Integer(compute="_compute_x_apikey_count")

    def _compute_x_apikey_count(self):
        keys = self.env["res.users.apikeys"].sudo()
        for role in self:
            role.x_apikey_count = keys.search_count([("x_role_id", "=", role.id)]) if role.id else 0

    def action_mcp_show_apikeys(self):
        action = self.env["ir.actions.actions"]._for_xml_id(
            "pan_mcp_pro_governance.action_mcp_governance_apikeys"
        )
        action["domain"] = [("x_role_id", "in", self.ids)]
        return action

    # Progressive-disclosure helper on the new-role form: pick a user
    # and the role's implied groups are seeded from theirs. Non-stored,
    # only meaningful at creation time; the view hides it once the role
    # is saved.
    x_copy_from_user_id = fields.Many2one(
        "res.users",
        string="Copy permissions from",
        store=False,
    )

    @api.onchange("x_copy_from_user_id")
    def _onchange_x_copy_from_user_id(self):
        for role in self:
            if role.x_copy_from_user_id:
                source_groups = compat.user_groups(role.x_copy_from_user_id)
                role.implied_ids = [fields.Command.set(source_groups.ids)]

    def _mcp_excess_group_ids(self, user):
        """Return the group ids this role implies that ``user`` does not have.

        The core API-key security invariant: a key can never grant more than
        its owner. An empty result means the role is a subset of the user's
        groups (eligible to bind a key). Single source of truth for the
        wizard's role filter, the key constraint, and ``make_key``.

        Both sides are compared as *effective* group sets. The role side is
        already a transitive closure; the user side has to be closed too,
        or the comparison is not like for like. A user with only
        ``base.group_user`` ticked on their form holds everything that
        group implies, but ``group_ids`` lists just the one row -- so a
        role implying ``base.group_user`` reported that group's own
        implications (``Technical Features`` and the role's backing group)
        as excess and refused a role the owner plainly covers.

        This normally stayed hidden because ``base_user_role`` syncs a
        role's whole group set onto the user, making the raw lists match by
        accident. It surfaced when the vendored auditlog tests ran first and
        that sync did not hold.

        The role's own backing group is left out. On Odoo 19 a non-empty
        role's ``all_implied_ids`` contains it, and an owner only holds it
        once the role is assigned to them, so every unassigned role came
        out as excess and vanished from the key wizard (#48).
        """
        self.ensure_one()
        role_group_ids = set(compat.implied_groups(self).ids) - {self.group_id.id}
        user_groups = compat.user_groups(user.sudo())
        user_group_ids = set(user_groups.ids) | set(compat.implied_groups(user_groups).ids)
        return role_group_ids - user_group_ids
