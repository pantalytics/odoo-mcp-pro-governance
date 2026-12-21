"""Create ``res_users_role.x_read_only`` before the ORM loads (#71).

Upgrades run next to live crons (see CLAUDE.md). Adding the column with its
default here lets PostgreSQL skip a row rewrite, and Odoo then skips its own
fill of the new field.
"""


def migrate(cr, version):
    if not version:
        return
    cr.execute(
        "ALTER TABLE res_users_role ADD COLUMN IF NOT EXISTS x_read_only boolean DEFAULT false"
    )
