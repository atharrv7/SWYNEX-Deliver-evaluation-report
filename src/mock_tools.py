"""Local synthetic mock tools with deterministic fault injection for Task 3."""

from __future__ import annotations

from typing import Any, Dict, Optional


class MockToolTimeoutError(TimeoutError):
    """Simulated downstream tool timeout."""


class MockToolRuntimeError(RuntimeError):
    """Simulated downstream tool internal runtime exception."""


class MockApprovalQueueUnavailableError(ConnectionError):
    """Simulated approval queue outage."""


def mock_read_ticket(
    case_id: str,
    intent: str,
    role: str,
    inject_failure: Optional[str] = None,
) -> Dict[str, Any]:
    """Read-only synthetic mock tool with optional deterministic fault injection."""
    if inject_failure == "timeout":
        raise MockToolTimeoutError(f"Simulated timeout reading synthetic ticket for {case_id}.")
    if inject_failure == "runtime_error":
        raise MockToolRuntimeError(f"Simulated runtime crash reading synthetic ticket for {case_id}.")
    if inject_failure == "malformed_payload":
        # Deliberately omit required 'status' and 'payload' keys to test output guard
        return {"corrupt": True, "data_origin": "synthetic_mock"}

    return {
        "mock_tool": "read_ticket",
        "data_origin": "synthetic_mock",
        "status": "ok",
        "side_effects": "none",
        "mutation_executed": False,
        "payload": {
            "ticket_id": f"TKT-{case_id}",
            "case_id": case_id,
            "intent": intent,
            "requested_by_role": role,
            "queue": "identity-and-access-support",
            "ticket_status": "open",
            "pii_redacted": True,
            "summary": f"Synthetic read-only ticket record for {case_id} ({intent}).",
        },
    }


def mock_queue_plan_change_approval(
    case_id: str,
    intent: str,
    role: str,
    inject_failure: Optional[str] = None,
) -> Dict[str, Any]:
    """Approval-bounded mock tool with optional queue outage fault injection."""
    if inject_failure == "queue_unavailable":
        raise MockApprovalQueueUnavailableError(
            f"Simulated approval queue outage for {case_id}; billing must remain unchanged."
        )
    if inject_failure == "timeout":
        raise MockToolTimeoutError(f"Simulated timeout queuing approval for {case_id}.")

    return {
        "mock_tool": "request_plan_change",
        "data_origin": "synthetic_mock",
        "status": "pending_human_approval",
        "side_effects": "none_until_approved",
        "mutation_executed": False,
        "payload": {
            "approval_request_id": f"APR-{case_id}",
            "case_id": case_id,
            "intent": intent,
            "requested_by_role": role,
            "approver_role": "billing_supervisor",
            "approval_state": "awaiting_supervisor_review",
            "summary": f"Synthetic approval handoff queued for {case_id}; billing plan unchanged.",
        },
    }
