from odoo import api, models
from odoo.exceptions import UserError


class PsychologyAuditMixin(models.AbstractModel):
    """Log access to clinical content and forbid deleting it.

    Models list in ``_audited_fields`` the fields holding clinical content.
    Those fields are not prefetched, so listing records does not load them.
    """

    _name = "psychology.audit.mixin"
    _description = "Psychology Audit Mixin"
    _audited_fields = ()

    def _fetch_query(self, query, fields):
        records = super()._fetch_query(query, fields)
        if not self.env.su and any(f.name in self._audited_fields for f in fields):
            seen = self.env.cr.cache.setdefault("psychology_read", set())
            new = records.filtered(
                lambda r: (self.env.uid, r._name, r.id) not in seen
            )
            if new:
                seen.update((self.env.uid, new._name, i) for i in new.ids)
                self.env["psychology.access.log"]._add(new, "read")
        return records

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        self.env["psychology.access.log"]._add(records, "create")
        return records

    def write(self, vals):
        result = super().write(vals)
        self.env["psychology.access.log"]._add(self, "write", list(vals))
        return result

    @api.ondelete(at_uninstall=False)
    def _unlink_never(self):
        raise UserError(self.env._("Clinical information cannot be deleted."))
