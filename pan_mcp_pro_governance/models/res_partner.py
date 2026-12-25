"""An API key cannot change the email address of its own owner.

That address receives the password reset link, so a key that can change it
can become the owner's full login. The check sits on the contact because every
route ends here: ``res.users.email`` is stored on the partner, and core writes
a user's own email with ``sudo()``. That is also why it holds for superuser
writes: model access never sees those. Core writes the contacts under a parent
as the superuser, so the owner comes from the key and not from ``env.user``.
"""

from odoo import _, models
from odoo.exceptions import AccessError


class ResPartner(models.Model):
    _inherit = "res.partner"

    def write(self, vals):
        if "email" in vals and self.env["res.users"]._get_api_key_role():
            own = self & self.env["res.users"]._mcp_api_key_owner().partner_id
            # The same address again is fine: a contact sync sends every field.
            if own and (own.sudo().email or "") != (vals["email"] or ""):
                raise AccessError(
                    _(
                        "An API key cannot change the email address of its own "
                        "user, because password resets go to that address.\n\n"
                        "To fix: change it in Odoo, signed in as that user."
                    )
                )
        return super().write(vals)
