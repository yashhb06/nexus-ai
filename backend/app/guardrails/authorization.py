"""Agent-side check that a request concerns only the signed-in employee.

This gives a clear refusal early. The boundary itself is the MCP server, which acts only on
the identity in the signed token whatever the agent does.
"""

import re

_EMPLOYEE_ID = re.compile(r"\bE[\s-]?(\d{3,6})\b", re.I)


def other_employee_ids(text: str, acting_employee_id: str) -> list[str]:
    mentioned = {f"E{digits}" for digits in _EMPLOYEE_ID.findall(text)}
    return sorted(mentioned - {acting_employee_id})
