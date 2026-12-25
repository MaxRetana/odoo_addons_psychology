from odoo import api, fields, models
from odoo.exceptions import UserError

from ..models.psychology_appointment import OPEN_STATES


class PsychologyAppointmentCancel(models.TransientModel):
    _name = "psychology.appointment.cancel"
    _description = "Cancel Appointment"

    appointment_id = fields.Many2one(
        "psychology.appointment", required=True, ondelete="cascade"
    )
    cancelled_by = fields.Selection(
        [("patient", "The patient"), ("practice", "The practice")],
        string="Cancelled by",
        required=True,
        help="A cancellation by the patient with less notice than the tolerance "
        "is charged and blocks new appointments until it is paid.",
    )
    reason = fields.Char(required=True)
    following = fields.Boolean(string="Also cancel the following of the series")
    reschedule = fields.Selection(
        [
            ("agreed", "Already agreed a new day and time with the patient"),
            ("choose", "Send the patient the nearest free times to choose"),
        ],
        help="When the practice cancels, the patient is told and offered another day.",
    )
    new_start = fields.Datetime(string="New day and time")
    options_preview = fields.Text(compute="_compute_options_preview")

    @api.depends("appointment_id", "reschedule")
    def _compute_options_preview(self):
        for wizard in self:
            appointment = wizard.appointment_id
            if wizard.reschedule != "choose" or not appointment:
                wizard.options_preview = False
                continue
            proposal = wizard.env["psychology.reschedule"].new(
                {"appointment_id": appointment.id}
            )
            slots = wizard.env["psychology.reschedule"]._next_free_hours(
                appointment.therapist_id, appointment.company_id, appointment.room_id
            )
            wizard.options_preview = "\n".join(proposal._format(s) for s in slots)

    def action_apply(self):
        self.ensure_one()
        appointment = self.appointment_id
        by_practice = self.cancelled_by == "practice"
        if by_practice and not self.reschedule:
            raise UserError(
                self.env._("Choose how the patient will be offered another day.")
            )
        if by_practice and self.reschedule == "agreed":
            if not self.new_start or self.new_start <= fields.Datetime.now():
                raise UserError(self.env._("Set the new day and time, in the future."))
        targets = appointment
        if self.following:
            first = appointment.series_id or appointment
            targets |= appointment.search(
                [
                    "|",
                    ("id", "=", first.id),
                    ("series_id", "=", first.id),
                    ("start", ">", appointment.start),
                    ("state", "in", OPEN_STATES),
                ]
            )
        targets.write(
            {
                "state": "cancelled",
                "cancel_reason": self.reason,
                "cancelled_by": self.cancelled_by,
                "cancel_date": fields.Datetime.now(),
            }
        )
        if by_practice:
            self._reschedule(appointment)

    def _reschedule(self, appointment):
        """Rescheduling goes by the practice's decision, so it is made with the
        rights of the practice, as the appointment was already the user's own.
        """
        proposal = self.env["psychology.reschedule"].sudo().create(
            {"appointment_id": appointment.id}
        )
        old = proposal._format(appointment.start)
        if self.reschedule == "agreed":
            new = appointment.sudo().create(
                {
                    "patient_id": appointment.patient_id.id,
                    "therapist_id": appointment.therapist_id.id,
                    "room_id": appointment.room_id.id,
                    "company_id": appointment.company_id.id,
                    "duration": appointment.duration,
                    "start": self.new_start,
                }
            )
            proposal.write({"state": "accepted", "new_appointment_id": new.id})
            proposal._notify_patient(
                self.env._("Your appointment was moved"),
                [
                    self.env._("Your appointment of %s was cancelled.", old),
                    self.env._(
                        "As agreed, your new appointment is on %s.",
                        proposal._format(new.start),
                    ),
                ],
            )
            return
        slots = self.env["psychology.reschedule"]._next_free_hours(
            appointment.therapist_id, appointment.company_id, appointment.room_id
        )
        if not slots:
            raise UserError(
                self.env._("There are no free times to offer. Choose a day instead.")
            )
        proposal.write(
            {"option_ids": [fields.Command.create({"start": s}) for s in slots]}
        )
        proposal._notify_patient(
            self.env._("Choose a new time for your appointment"),
            [
                self.env._("Your appointment of %s was cancelled.", old),
                self.env._("These times are free, choose the one that suits you:"),
                *[f"- {proposal._format(s)}" for s in slots],
                proposal._reschedule_instructions(),
            ],
        )
