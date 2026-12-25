import base64
from itertools import groupby

from werkzeug.exceptions import NotFound

from odoo import fields, http
from odoo.exceptions import ValidationError
from odoo.http import content_disposition, request
from odoo.tools import format_date, format_datetime

from odoo.addons.portal.controllers.portal import CustomerPortal

BASE = "/my/psychology"
MAX_UPLOAD = 5 * 1024 * 1024


class PsychologyPortal(CustomerPortal):
    def _patients(self):
        return request.env["psychology.patient"]._portal_patients(
            request.env.user.partner_id
        )

    def _patient(self, patient_id):
        """The requested patient, only if the user acts for them."""
        patients = self._patients()
        if not patient_id:
            return patients[:1]
        found = patients.filtered(lambda p: str(p.id) == str(patient_id))
        if not found:
            raise NotFound()
        return found

    def _consents(self):
        partner = request.env.user.partner_id
        consents = request.env["psychology.consent"].sudo()
        return consents.search([("patient_id", "in", self._patients().ids)]).filtered(
            lambda c: c.state != "draft"
            or (c.template_id.approved and c.signer_id.id in (False, partner.id))
        )

    def _consent(self, consent_id):
        found = self._consents().filtered(lambda c: c.id == consent_id)
        if not found:
            raise NotFound()
        return found

    def _local(self, value, pattern="short"):
        """Dates are shown in the time zone of the practice's working hours."""
        calendar = request.env.company.sudo().resource_calendar_id
        return format_datetime(
            request.env, value, tz=calendar.tz or None, dt_format=pattern
        )

    def _schedule_days(self, patient):
        """The schedule of the patient's therapist, grouped by local day."""
        calendar = patient.company_id.resource_calendar_id
        days = [
            (
                format_date(request.env, day, date_format="full"),
                [
                    (fields.Datetime.to_string(slot), self._local(slot, "HH:mm"), free)
                    for slot, free in slots
                ],
            )
            for day, slots in groupby(
                request.env["psychology.appointment"]._portal_schedule(patient),
                key=lambda s: fields.Datetime.context_timestamp(
                    patient.with_context(tz=calendar.tz), s[0]
                ).date(),
            )
        ]
        return days, calendar

    @http.route(f"{BASE}/appointments", auth="user", website=True)
    def psychology_appointments(self, booked=None):
        appointments = (
            request.env["psychology.appointment"]
            .sudo()
            .search([("patient_id", "in", self._patients().ids)], order="start desc")
        )
        now = fields.Datetime.now()
        states = dict(
            appointments._fields["state"]._description_selection(request.env)
        )
        return request.render(
            "psychology_portal.portal_appointments",
            {
                "page_name": "psychology_appointments",
                "upcoming": appointments.filtered(lambda a: a.start >= now)[::-1],
                "past": appointments.filtered(lambda a: a.start < now),
                "states": states,
                "local": self._local,
                "booked": booked,
                "can_book": bool(self._patients()),
                "owed": self._patients()._get_pending_penalties(),
            },
        )

    @http.route(
        f"{BASE}/book", auth="user", website=True, methods=["GET", "POST"]
    )
    def psychology_book(self, patient_id=None, start=None):
        patient = self._patient(patient_id)
        if not patient:
            raise NotFound()
        appointment_model = request.env["psychology.appointment"]
        error = None
        if request.httprequest.method == "POST":
            try:
                # A booking that fails halfway must not stay: we catch the error.
                with request.env.cr.savepoint():
                    appointment_model._portal_book(
                        patient, fields.Datetime.to_datetime(start)
                    )
                return request.redirect(f"{BASE}/appointments?booked=1")
            except ValidationError as exception:
                error = exception.args[0]
            except ValueError:
                error = request.env._("That time is no longer available.")
        days, calendar = self._schedule_days(patient)
        return request.render(
            "psychology_portal.portal_book",
            {
                "page_name": "psychology_book",
                "patients": self._patients(),
                "patient": patient,
                "days": days,
                "owed": patient._get_pending_penalties(),
                "local": self._local,
                "has_free": any(free for _day, slots in days for *_x, free in slots),
                "error": error,
                "timezone": calendar.tz,
            },
        )

    @http.route(
        f"{BASE}/receipts", auth="user", website=True, methods=["GET", "POST"]
    )
    def psychology_receipts(self, patient_id=None, reference=None, **post):
        patient = self._patient(patient_id)
        if not patient:
            raise NotFound()
        receipts = request.env["psychology.receipt"].sudo()
        owed = patient._get_pending_penalties()
        error = None
        if request.httprequest.method == "POST":
            upload = request.httprequest.files.get("file")
            chosen = set(request.httprequest.form.getlist("appointment_ids"))
            try:
                if not upload:
                    raise ValidationError(request.env._("Attach your receipt."))
                content = upload.read(MAX_UPLOAD + 1)
                if len(content) > MAX_UPLOAD:
                    raise ValidationError(
                        request.env._("The receipt cannot be larger than 5 MB.")
                    )
                # The patient can only point at what they owe.
                appointments = owed.filtered(lambda a: str(a.id) in chosen)
                with request.env.cr.savepoint():
                    receipts.create(
                        {
                            "patient_id": patient.id,
                            "appointment_ids": [fields.Command.set(appointments.ids)],
                            "file": base64.b64encode(content),
                            "filename": upload.filename,
                            "reference": (reference or "")[:100],
                            "uploaded_by_id": request.env.user.id,
                        }
                    )
                return request.redirect(
                    f"{BASE}/receipts?patient_id={patient.id}&sent=1"
                )
            except ValidationError as exception:
                error = exception.args[0]
        history = receipts.search([("patient_id", "=", patient.id)])
        return request.render(
            "psychology_portal.portal_receipts",
            {
                "page_name": "psychology_receipts",
                "patients": self._patients(),
                "patient": patient,
                "owed": owed,
                "history": history,
                "states": dict(history._fields["state"]._description_selection(request.env)),
                "local": self._local,
                "sent": post.get("sent"),
                "error": error,
            },
        )

    @http.route(
        f"{BASE}/reschedule/<int:proposal_id>",
        auth="user",
        website=True,
        methods=["GET", "POST"],
    )
    def psychology_reschedule(self, proposal_id, start=None, patient_id=None):
        proposal = request.env["psychology.reschedule"].sudo().browse(proposal_id)
        if not proposal.exists() or proposal.patient_id not in self._patients():
            raise NotFound()
        patient = proposal.patient_id
        appointment_model = request.env["psychology.appointment"]
        action_url = f"{BASE}/reschedule/{proposal.id}"
        error = None
        if request.httprequest.method == "POST" and proposal.state == "open":
            try:
                with request.env.cr.savepoint():
                    appointment_model._portal_book(
                        patient, fields.Datetime.to_datetime(start), proposal
                    )
                return request.redirect(f"{BASE}/appointments?booked=1")
            except ValidationError as exception:
                error = exception.args[0]
            except ValueError:
                error = request.env._("That time is no longer available.")
        # What is shown is always what is free now.
        offers = [
            (fields.Datetime.to_string(slot), self._local(slot, "medium"))
            for slot in proposal._portal_offers()
        ]
        days, calendar = self._schedule_days(patient)
        return request.render(
            "psychology_portal.portal_reschedule",
            {
                "page_name": "psychology_reschedule",
                "proposal": proposal,
                "patient": patient,
                "offers": offers,
                "days": days,
                "timezone": calendar.tz,
                "expired": proposal.state == "open" and proposal._portal_expired(),
                "action_url": action_url,
                "local": self._local,
                "error": error,
            },
        )

    @http.route(f"{BASE}/documents", auth="user", website=True)
    def psychology_documents(self):
        return request.render(
            "psychology_portal.portal_documents",
            {"page_name": "psychology_documents", "consents": self._consents()},
        )

    @http.route(f"{BASE}/documents/<int:consent_id>", auth="user", website=True)
    def psychology_document(self, consent_id, signed=None):
        return request.render(
            "psychology_portal.portal_document",
            {
                "page_name": "psychology_documents",
                "consent": self._consent(consent_id),
                "signed": signed,
            },
        )

    @http.route(
        f"{BASE}/documents/<int:consent_id>/sign",
        type="jsonrpc",
        auth="user",
        website=True,
    )
    def psychology_sign(self, consent_id, signature=None, name=None):
        consent = self._consent(consent_id)
        if consent.state != "draft":
            return {"error": request.env._("This document is already signed.")}
        if not signature:
            return {"error": request.env._("Draw your signature.")}
        consent.write(
            {"signer_id": request.env.user.partner_id.id, "signature": signature}
        )
        # Still sudo, but env.uid stays the portal user: it is who recorded it.
        consent.action_sign()
        return {
            "force_refresh": True,
            "redirect_url": f"{BASE}/documents/{consent.id}?signed=1",
        }

    @http.route(f"{BASE}/documents/<int:consent_id>/pdf", auth="user", website=True)
    def psychology_document_pdf(self, consent_id):
        consent = self._consent(consent_id)
        content, kind = (
            request.env["ir.actions.report"]
            .sudo()
            ._render_qweb_pdf("psychology_consent.action_report_consent", consent.ids)
        )
        return request.make_response(
            content,
            headers=[
                (
                    "Content-Type",
                    "application/pdf" if kind == "pdf" else "text/html",
                ),
                ("Content-Disposition", content_disposition("consent.pdf")),
            ],
        )
