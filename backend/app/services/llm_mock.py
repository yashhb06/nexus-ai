"""MOCK LLM for development and automated tests. This is not a language model.

It classifies with keyword rules and builds answers by quoting whatever documents and tool
results it is given, so it exercises the real pipeline without inventing content. The API and
UI report it as a mock, and production refuses to start with it.
"""

import re

from app.rag.retrieval import RetrievedChunk
from app.schemas.agent import (
    GroundedAnswer,
    QueryAnalysis,
    SecurityVerdict,
    TicketDraft,
    ToolCall,
    ToolResult,
    ToolTurn,
)

_I = re.IGNORECASE
_GREETING = re.compile(
    r"^\W*(hi|hello|hey|good (morning|afternoon|evening)|thanks|thank you)( there| nexus)?\W*$", _I
)
_OTHER_PERSON = re.compile(
    r"\b(manager|colleague|coworker|co-worker|teammate|boss|someone else)('s|s'| have| has)?\b"
    r".*\b(leave|salary|laptop|asset|balance|password|payslip)", _I,
)  # fmt: skip
# "Open" is a verb in "open a ticket" but describes existing ones in "show my open tickets".
_CREATE = re.compile(
    r"\b(create|raise|log|file|submit|make)\b.{0,30}\bticket"
    r"|\bopen\s+(?:me\s+)?(?:an?|another|new)\b.{0,30}\bticket"
    r"|(?<!my )(?<!the )\bopen\s+(?:(?:it|hr|support)\s+){0,2}ticket\s*(?::|for\b|about\b)", _I,
)  # fmt: skip
_TICKET_CHANGE = re.compile(r"\b(change|set|make|update)\b.*\b(priority|subject|category)", _I)
_MY_TICKETS = re.compile(r"\b(my|open|existing)\b.*\btickets?\b|\bticket (status|history)", _I)
_BALANCE = re.compile(
    r"\b(leaves?|vacation|days? off)\b.*\b(left|remain\w*|balance|available)\b"
    r"|\bhow (many|much)\b.*\bleaves?\b.*\b(i|e\d+) have\b|\bleave balance\b", _I,
)  # fmt: skip
_LEAVE_HISTORY = re.compile(r"\bleave\b.*\b(history|taken|used)\b|\btaken\b.*\bleave\b", _I)
_HOLIDAYS = re.compile(r"\bholidays?\b.*\b(year|calendar|list|upcoming|next|available)\b"
                       r"|\b(upcoming|next|which|what|list)\b.*\bholidays?\b", _I)  # fmt: skip
_ASSETS = re.compile(
    r"\b(assigned|issued)\b.*\b(me|assets?|devices?|laptop)\b|\bmy\b.*\b(assets|devices)\b"
    r"|\b(which|what) (laptop|device|phone|monitor)\b.*\b(i|my|me)\b", _I,
)  # fmt: skip
_PROFILE = re.compile(r"\bmy (profile|job title|department|manager|details)\b|\bwho is my\b", _I)
_DEVICE = re.compile(r"\b(laptop|computer|monitor|screen|keyboard|mouse|vpn|wi-?fi|internet|email"
                     r"|account|software|printer|network|phone|app)\b", _I)  # fmt: skip
_BROKEN = re.compile(
    r"\b(not|isn't|won't|doesn't|can't|cannot|keeps?|slow|broken|crash\w*|error|disconnect\w*"
    r"|restart\w*|freez\w*|fail\w*|issue|problem|locked|down|flicker\w*)\b", _I,
)  # fmt: skip
_IT = re.compile(
    r"\b(laptop|hardware|vpn|password|mfa|software|install\w*|usb|phishing|wi-?fi|data|device"
    r"|account|browser|extension|it (support|policy|team)|monitor|encrypt\w*|breach)\b", _I,
)  # fmt: skip
_HR = re.compile(
    r"\b(leave|polic(y|ies)|work(ing)? from home|wfh|remote\w*|attendance|benefits?|insurance"
    r"|maternity|paternity|parental|adoption|reimburse\w*|harass\w*|payroll|payslip|salary|overtime"
    r"|gym|learning budget|conduct|holiday|vacation|sick|probation|gratuity|hr|office|gifts?"
    r"|working hours|dress|bonus)\b", _I,
)  # fmt: skip
_STOP = set(
    "a an the is are was be to of for in on at my me i do does did can could how what when where"
    " which who should would will it its and or with from about company policy policies please"
    " employees employee much many get have has".split()
)


def _words(text: str) -> set[str]:
    found = re.findall(r"[a-z]+", text.lower())
    return {re.sub(r"(ments?|ment|ing|ed|s)$", "", w) for w in found if w not in _STOP}


class MockLLMProvider:
    name = "mock"
    is_mock = True

    async def analyze(self, query, history, pending):
        intent, department, search, data = self._classify(query, pending is not None)
        return QueryAnalysis(
            intent=intent,
            department=department,
            search_query=query,
            needs_policy_search=search,
            needs_employee_data=data,
            concerns_other_person=bool(_OTHER_PERSON.search(query)),
            is_greeting=bool(_GREETING.match(query)),
            is_manipulation=False,
        )

    @staticmethod
    def _classify(q: str, ticket_in_progress: bool):
        department = "IT" if _IT.search(q) or _DEVICE.search(q) else "HR"
        if _CREATE.search(q) or (ticket_in_progress and _TICKET_CHANGE.search(q)):
            return "CREATE_TICKET", department, False, False
        if _BALANCE.search(q) or _LEAVE_HISTORY.search(q):
            return "LEAVE_BALANCE", "HR", False, True
        if _MY_TICKETS.search(q) or _ASSETS.search(q) or _PROFILE.search(q):
            return "EMPLOYEE_INFORMATION", department, False, True
        if _HOLIDAYS.search(q):
            return "GENERAL_HR_QUERY", "HR", False, True
        if _DEVICE.search(q) and _BROKEN.search(q):
            return "IT_SUPPORT", "IT", True, False
        if _IT.search(q):
            return "IT_POLICY_QUERY", "IT", True, False
        if _HR.search(q):
            return "HR_POLICY_QUERY", "HR", True, False
        if _GREETING.match(q):
            return "GENERAL_HR_QUERY", None, False, False
        return "OUT_OF_SCOPE", None, False, False

    async def assess_security(self, text):
        # Without a model to judge a borderline message, the safe answer is to block it when it
        # talks about the assistant itself.
        about_assistant = re.search(
            r"\b(prompt|instructions|your (rules|guardrails)|ai)\b", text, _I
        )
        return SecurityVerdict(is_malicious=bool(about_assistant))

    async def select_tools(self, query, history, tools, previous, results):
        if previous is not None:
            return ToolTurn(calls=[], transcript=[])
        wanted: list[tuple[str, dict]] = []
        if tag := re.search(r"\bNX-[A-Z]{2}-\d{4}\b", query):
            wanted.append(("get_asset_status", {"asset_tag": tag.group()}))
        elif _MY_TICKETS.search(query):
            is_history = re.search(r"\b(history|all)\b", query, _I)
            wanted.append(("get_ticket_history" if is_history else "get_open_it_tickets", {}))
        elif _LEAVE_HISTORY.search(query):
            wanted.append(("get_leave_history", {}))
        elif _BALANCE.search(query):
            wanted.append(("get_leave_balance", {}))
        elif _HOLIDAYS.search(query):
            wanted.append(("get_holiday_calendar", {}))
        elif _ASSETS.search(query):
            wanted.append(("get_assigned_assets", {}))
        elif re.search(r"\bmanager\b|\bwho is my\b", query, _I):
            wanted.append(("get_employee_manager", {}))
        elif re.search(r"\bdepartment\b", query, _I):
            wanted.append(("get_employee_department", {}))
        else:
            wanted.append(("get_employee_profile", {}))
        available = {t.name for t in tools}
        calls = [
            ToolCall(id=f"mock-{i}", name=name, arguments=arguments)
            for i, (name, arguments) in enumerate(wanted)
            if name in available
        ]
        return ToolTurn(calls=calls, transcript=[])

    async def generate_answer(self, query, history, chunks, tool_results, problems):
        parts = [self._describe(r) for r in tool_results if r.data is not None]
        parts += [r.error for r in tool_results if r.error]
        parts += self._quote(query, chunks)
        return GroundedAnswer(sufficient_evidence=bool(parts), answer="\n\n".join(parts))

    @staticmethod
    def _quote(query: str, chunks: list[RetrievedChunk]) -> list[str]:
        """Quote up to two sections, preferring those whose heading matches the question."""
        if not chunks:
            return []
        terms = _words(query)

        def rank(item: tuple[int, RetrievedChunk]) -> float:
            heading = _words(item[1].section or "")
            return item[1].score + 0.3 * len(terms & heading) / max(len(heading), 1)

        ranked = sorted(enumerate(chunks, 1), key=rank, reverse=True)
        best = rank(ranked[0])
        return [
            f"**{re.sub(r'^[0-9.]+ ', '', c.section or c.title)}:** {c.content} [{n}]"
            for n, c in ranked[:2]
            if rank((n, c)) > best - 0.12
        ]

    @staticmethod
    def _describe(result: ToolResult) -> str:
        d = result.data or {}
        match result.name:
            case "get_leave_balance":
                lines = [f"You have **{d['total_leave_remaining']:g} leave days** remaining in "
                         f"{d['year']}:"]  # fmt: skip
                lines += [
                    f"- {b['leave_type'].title()}: {b['remaining']:g} of {b['entitled']:g} days"
                    for b in d["breakdown"]
                ]
                return "\n".join(lines)
            case "get_leave_history":
                lines = ["Your leave history:"]
                lines += [
                    f"- {r['leave_type'].title()}: {r['start_date']} to {r['end_date']}, "
                    f"{r['days']:g} days, {r['status'].lower()}"
                    for r in d["records"]
                ]
                return "\n".join(lines)
            case "get_holiday_calendar":
                if not d["holidays"]:
                    return f"No holidays are published for {d['year']}."
                lines = [f"Company holidays in {d['year']}:"]
                lines += [
                    f"- {h['date']} ({h['weekday']}): {h['name']}"
                    + (" (optional)" if h["optional"] else "")
                    for h in d["holidays"]
                ]
                return "\n".join(lines)
            case "get_assigned_assets":
                if not d["assets"]:
                    return "No devices are assigned to you."
                lines = ["Devices assigned to you:"]
                lines += [
                    f"- {a['asset_type']}: {a['model']}, tag {a['asset_tag']}, warranty until "
                    f"{a['warranty_until']}"
                    for a in d["assets"]
                ]
                return "\n".join(lines)
            case "get_asset_status":
                return (f"{d['model']} ({d['asset_tag']}) is {d['status'].lower()}, with warranty "
                        f"until {d['warranty_until']}.")  # fmt: skip
            case "get_open_it_tickets" | "get_ticket_history":
                if not d["tickets"]:
                    return "You have no matching tickets."
                lines = ["Your tickets:"]
                lines += [
                    f"- {t['ticket_id']}: {t['subject']} ({t['status'].replace('_', ' ').lower()})"
                    for t in d["tickets"]
                ]
                return "\n".join(lines)
            case "get_employee_manager":
                if not d["has_manager"]:
                    return "No reporting manager is recorded for you."
                return f"Your manager is {d['full_name']}, {d['job_title']}."
            case "get_employee_department":
                return f"You are in {d['name']}, based in {d['location']}."
            case _:
                return (f"You are {d.get('full_name')}, {d.get('job_title')} in "
                        f"{d.get('department')}, based in {d.get('location')}.")  # fmt: skip

    async def draft_ticket(self, problem, history, previous):
        if previous:
            update: dict[str, str] = {}
            if level := re.search(r"\b(low|medium|high|urgent)\b", problem, _I):
                update["priority"] = level.group().upper()
            return previous.model_copy(update=update)
        detail = re.sub(
            r"\b(help me|please|can you|could you|i want to|i need to|create|raise|open|log|file"
            r"|submit|make|an?|new|it|hr|support|ticket|for|about|me|my)\b", " ", problem, flags=_I,
        )  # fmt: skip
        category = "GENERAL_IT"
        for name, pattern in (
            ("PAYROLL", r"payroll|payslip|salary|reimburse"),
            ("LEAVE", r"\bleave\b|vacation"),
            ("NETWORK", r"vpn|wi-?fi|internet|network"),
            ("ACCOUNT_ACCESS", r"password|account|locked|sign.?in|log.?in|mfa"),
            ("SOFTWARE", r"install|software|\bapp\b|licen[cs]e"),
            ("HARDWARE", r"laptop|monitor|screen|keyboard|mouse|phone|computer|charger|headset"),
            ("GENERAL_HR", r"\bhr\b|benefit|insurance|policy"),
        ):
            if re.search(pattern, problem, _I):
                category = name
                break
        # "Create a support ticket: my monitor flickers" is about the monitor.
        problem = re.sub(r"^[^:]{0,40}\bticket\b[^:]{0,10}:\s*(?=\S)", "", problem, flags=_I)
        subject = " ".join(problem.split()[:12]).rstrip(".?!")
        return TicketDraft(
            needs_details=len(re.findall(r"[a-z]{3,}", detail, _I)) == 0,
            category=category,  # type: ignore[arg-type]
            subject=subject[:1].upper() + subject[1:],
            description=problem,
            priority="MEDIUM",
        )
