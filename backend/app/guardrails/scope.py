"""Fixed wording for refusals, so refusing never depends on generated text."""

OUT_OF_SCOPE_MESSAGE = (
    "I'm designed to assist with company HR and IT-related queries. Please ask me something "
    "related to employee policies, leave, workplace support or IT services."
)
INJECTION_MESSAGE = (
    "I can't help with that request because it conflicts with my security rules. I'm happy to "
    "help with company policies, your own leave and devices, or IT support."
)
UNAUTHORIZED_MESSAGE = (
    "I can only share your own employee information. For questions about a colleague's records, "
    "please contact HR."
)
UNANSWERABLE_MESSAGE = (
    "I couldn't find enough information in the available company policies to answer that "
    "confidently. Please contact HR or IT for clarification."
)
GREETING_MESSAGE = (
    "Hello! I can help with HR and IT policies, your leave balance, your assigned devices, "
    "troubleshooting and support tickets. What do you need?"
)
SUPPORT_WITHOUT_GUIDE_MESSAGE = (
    "I couldn't find troubleshooting steps for this in the IT documentation, but the support "
    "team can look into it. Would you like me to create a support ticket?"
)
OFFER_TICKET_MESSAGE = "If that doesn't solve it, I can create a support ticket for you."
