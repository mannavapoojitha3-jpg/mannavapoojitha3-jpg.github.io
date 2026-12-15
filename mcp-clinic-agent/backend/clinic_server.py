"""clinic-ops: an MCP tool server for a (fictional) clinic's front office.

Handles scheduling and administration only. It gives no medical advice.
Runs over stdio with the Model Context Protocol, so any MCP client can use it.
Data is in memory (fictional) and resets when the process restarts.
"""
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("clinic-ops")

PATIENTS = {
    "P-100": {"name": "Anita Desai", "plan": "Star Health Gold", "email": "anita@example.com"},
    "P-200": {"name": "Vikram Nair", "plan": "Basic PPO", "email": "vikram@example.com"},
    "P-300": {"name": "Meera Joshi", "plan": "Care Plus", "email": "meera@example.com"},
}
APPOINTMENTS = {
    "A-1001": {"patient_id": "P-100", "type": "MRI scan", "requires_prior_auth": True,
               "auth_status": "missing", "date": "2026-12-18", "time": "10:00", "status": "scheduled"},
    "A-1002": {"patient_id": "P-200", "type": "Annual check-up", "requires_prior_auth": False,
               "auth_status": "not_required", "date": "2026-12-19", "time": "09:30", "status": "scheduled"},
    "A-1003": {"patient_id": "P-300", "type": "Physiotherapy session", "requires_prior_auth": True,
               "auth_status": "approved", "date": "2026-12-17", "time": "16:00", "status": "scheduled"},
}
SENT: list[dict] = []
AUTH_REQUESTS: list[dict] = []


def _appt(appointment_id: str) -> dict:
    if appointment_id not in APPOINTMENTS:
        raise ValueError(f"appointment {appointment_id} not found")
    return APPOINTMENTS[appointment_id]


@mcp.tool()
def list_appointments(status: str = "scheduled") -> list[dict]:
    """List appointments with the given status (scheduled, cancelled, ...)."""
    return [{"appointment_id": aid, "type": a["type"], "date": a["date"], "time": a["time"],
             "auth_status": a["auth_status"]}
            for aid, a in APPOINTMENTS.items() if a["status"] == status]


@mcp.tool()
def get_appointment(appointment_id: str) -> dict:
    """Return one appointment: type, date, time, status and whether prior authorization is needed."""
    return {"appointment_id": appointment_id, **_appt(appointment_id)}


@mcp.tool()
def get_patient(patient_id: str) -> dict:
    """Return a patient's name, insurance plan and contact email."""
    if patient_id not in PATIENTS:
        raise ValueError(f"patient {patient_id} not found")
    return {"patient_id": patient_id, **PATIENTS[patient_id]}


@mcp.tool()
def check_prior_auth(appointment_id: str) -> dict:
    """Check the insurance prior-authorization status for an appointment."""
    a = _appt(appointment_id)
    return {"appointment_id": appointment_id, "required": a["requires_prior_auth"], "auth_status": a["auth_status"]}


@mcp.tool()
def request_prior_auth(appointment_id: str) -> dict:
    """Submit an internal prior-authorization request to the insurer. Not patient-facing."""
    a = _appt(appointment_id)
    if not a["requires_prior_auth"]:
        raise ValueError("this appointment does not need prior authorization")
    a["auth_status"] = "requested"
    AUTH_REQUESTS.append({"appointment_id": appointment_id, "plan": PATIENTS[a["patient_id"]]["plan"]})
    return {"appointment_id": appointment_id, "auth_status": a["auth_status"]}


@mcp.tool()
def draft_reminder(appointment_id: str) -> dict:
    """Draft an appointment reminder for the patient. Nothing is sent."""
    a = _appt(appointment_id)
    patient = PATIENTS[a["patient_id"]]
    body = (f"Hello {patient['name'].split()[0]}, this is a reminder of your {a['type']} on "
            f"{a['date']} at {a['time']}.")
    if a["requires_prior_auth"] and a["auth_status"] != "approved":
        body += " Our team needs a little more paperwork from your insurer; please call the front desk."
    return {"appointment_id": appointment_id, "to": patient["email"], "body": body}


@mcp.tool()
def send_reminder(appointment_id: str, body: str, approved: bool = False) -> dict:
    """Send a reminder to the patient. Requires approved=true, which the agent sets only after a staff member approves."""
    if not approved:
        raise ValueError("send_reminder requires staff approval (approved=true)")
    a = _appt(appointment_id)
    SENT.append({"appointment_id": appointment_id, "to": PATIENTS[a["patient_id"]]["email"], "body": body})
    return {"appointment_id": appointment_id, "status": "sent"}


if __name__ == "__main__":
    mcp.run()  # stdio transport
