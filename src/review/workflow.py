"""Allowed review transitions. approve/reject are final; nothing is decided automatically."""
ACTIONS = {"investigate": "investigating", "request_clarification": "awaiting_clarification",
           "escalate": "escalated", "approve": "approved", "reject": "rejected"}
FINAL = ("approved", "rejected")
STATUSES = ("open", *ACTIONS.values())
PROPOSALS = ("amount_date_candidate",)

def allowed_actions(status):
    if status in FINAL:
        return []
    return [a for a, new in ACTIONS.items() if new != status]

def next_status(status, action):
    if action not in allowed_actions(status):
        raise ValueError(f"'{action}' is not allowed from '{status}'")
    return ACTIONS[action]
