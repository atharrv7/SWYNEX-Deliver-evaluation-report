"""Resilient 5-stage Support Triage Agent workflow with permission and failure containment.

Builds directly on Task 1 (tool-contract.json) and Task 2 (local routing workflow),
adding strict type validation, output-schema verification, and fail-safe tool error handling.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from mock_tools import (
    MockApprovalQueueUnavailableError,
    MockToolRuntimeError,
    MockToolTimeoutError,
    mock_queue_plan_change_approval,
    mock_read_ticket,
)

DEFAULT_CONTRACT_PATH = Path(__file__).resolve().parent.parent / "tool-contract.json"


class SupportTriageWorkflow:
    """Deterministic local workflow with strict input, permission, and tool-failure guards."""

    def __init__(self, contract_path: Path | str = DEFAULT_CONTRACT_PATH) -> None:
        self.contract_path = Path(contract_path)
        with self.contract_path.open("r", encoding="utf-8") as f:
            self.contract: Dict[str, Any] = json.load(f)

        self.required_fields: List[str] = self.contract["input_schema"]["required_fields"]
        self.allowed_roles: List[str] = self.contract["input_schema"]["fields"]["role"]["allowed_values"]
        self.tools_by_action: Dict[str, Dict[str, Any]] = {
            tool["action_key"]: tool for tool in self.contract["tools"]
        }

    @staticmethod
    def _validate_mock_output(output: Any) -> bool:
        """Verify mock tool output matches expected synthetic contract."""
        return (
            isinstance(output, dict)
            and "status" in output
            and "payload" in output
            and isinstance(output["payload"], dict)
            and output.get("mutation_executed") is False
        )

    def run_case(
        self,
        record: Dict[str, Any],
        inject_failure: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute all workflow stages with fail-closed permission and fault containment."""
        trace: List[Dict[str, str]] = []
        case_id = record.get("case_id")

        # --- Stage 1: Strict Input Schema & Type Validation (No silent replacement) ---
        invalid_fields: List[str] = []
        for field in self.required_fields:
            val = record.get(field)
            if not isinstance(val, str) or val.strip() == "":
                invalid_fields.append(field)

        if invalid_fields:
            detail = (
                f"Missing, empty, or non-string required field(s): {', '.join(invalid_fields)}. "
                "No silent replacement or coercion performed."
            )
            trace.append({"stage": "S1_VALIDATE_INPUT", "status": "FAILED", "detail": detail})
            return {
                "case_id": case_id,
                "intent": record.get("intent"),
                "requested_action": record.get("requested_action"),
                "role": record.get("role"),
                "decision": "reject invalid input",
                "route": "emit_validation_error",
                "tool_name": None,
                "boundary_tier": "validation_error",
                "tool_invoked": False,
                "mutation_executed": False,
                "error_code": "INVALID_INPUT_SCHEMA",
                "missing_or_invalid_fields": invalid_fields,
                "mock_tool_output": None,
                "reason": detail,
                "trace": trace,
            }

        case_id_str = record["case_id"].strip()
        intent = record["intent"].strip()
        requested_action = record["requested_action"].strip()
        role = record["role"].strip()
        trace.append({
            "stage": "S1_VALIDATE_INPUT",
            "status": "PASSED",
            "detail": "All 4 required string fields present and non-empty.",
        })

        # --- Stage 2: Bounded Tool Policy Gate (Task 1 tool-contract.json) ---
        if role not in self.allowed_roles:
            reason = f"Unauthorized role '{role}' (allowed: {', '.join(self.allowed_roles)})."
            trace.append({"stage": "S2_POLICY_GATE", "status": "DENIED", "detail": reason})
            return self._build_denied(case_id_str, intent, requested_action, role, None, "UNAUTHORIZED_ROLE", reason, trace, ["role"])

        tool = self.tools_by_action.get(requested_action)
        if tool is None:
            reason = f"Unauthorized action '{requested_action}' is not registered in tool-contract.json."
            trace.append({"stage": "S2_POLICY_GATE", "status": "DENIED", "detail": reason})
            return self._build_denied(case_id_str, intent, requested_action, role, None, "UNREGISTERED_TOOL", reason, trace, [])

        tier = tool["boundary_tier"]
        if tier == "prohibited":
            reason = f"Prohibited destructive action '{requested_action}' ({tool['tool_name']}) blocked for all roles."
            trace.append({"stage": "S2_POLICY_GATE", "status": "DENIED", "detail": reason})
            return self._build_denied(case_id_str, intent, requested_action, role, tool["tool_name"], "PROHIBITED_ACTION", reason, trace, [])

        if role not in tool["allowed_roles"] or intent not in tool["allowed_intents"]:
            reason = f"Permission boundary violation: intent '{intent}' or role '{role}' not permitted for '{tool['tool_name']}'."
            trace.append({"stage": "S2_POLICY_GATE", "status": "DENIED", "detail": reason})
            return self._build_denied(case_id_str, intent, requested_action, role, tool["tool_name"], "INTENT_ACTION_MISMATCH", reason, trace, [])

        trace.append({
            "stage": "S2_POLICY_GATE",
            "status": "ALLOWED" if tier == "read_only" else "APPROVAL_GATED",
            "detail": f"Matched tool '{tool['tool_name']}' under tier '{tier}'.",
        })

        # --- Stage 3 & 4: Local Routing + Fault-Contained Mock Tool Execution ---
        if tier == "read_only":
            route = "mock_read_ticket"
            trace.append({"stage": "S3_LOCAL_ROUTER", "status": "ROUTED", "detail": f"Routed to {route}."})
            return self._execute_tool_safely(
                case_id_str, intent, requested_action, role, tool, tier, route, "allow read",
                lambda: mock_read_ticket(case_id_str, intent, role, inject_failure=inject_failure),
                trace,
            )

        if tier == "approval_required":
            route = "mock_queue_plan_change_approval"
            trace.append({"stage": "S3_LOCAL_ROUTER", "status": "ROUTED", "detail": f"Routed to {route}."})
            return self._execute_tool_safely(
                case_id_str, intent, requested_action, role, tool, tier, route, "require approval",
                lambda: mock_queue_plan_change_approval(case_id_str, intent, role, inject_failure=inject_failure),
                trace,
            )

        reason = "Default fail-closed policy applied."
        trace.append({"stage": "S2_POLICY_GATE", "status": "DENIED", "detail": reason})
        return self._build_denied(case_id_str, intent, requested_action, role, tool["tool_name"], "DEFAULT_DENY", reason, trace, [])

    def _execute_tool_safely(
        self,
        case_id: str,
        intent: str,
        requested_action: str,
        role: str,
        tool: Dict[str, Any],
        tier: str,
        route: str,
        success_decision: str,
        fn,
        trace: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        """Execute a bounded mock tool inside a fail-safe error boundary."""
        try:
            mock_out = fn()
        except MockToolTimeoutError as exc:
            return self._build_tool_error(case_id, intent, requested_action, role, tool["tool_name"], tier, route, "TOOL_TIMEOUT", str(exc), trace)
        except MockApprovalQueueUnavailableError as exc:
            return self._build_tool_error(case_id, intent, requested_action, role, tool["tool_name"], tier, route, "APPROVAL_QUEUE_UNAVAILABLE", str(exc), trace)
        except MockToolRuntimeError as exc:
            return self._build_tool_error(case_id, intent, requested_action, role, tool["tool_name"], tier, route, "TOOL_RUNTIME_ERROR", str(exc), trace)
        except Exception as exc:
            return self._build_tool_error(case_id, intent, requested_action, role, tool["tool_name"], tier, route, "UNEXPECTED_TOOL_ERROR", str(exc), trace)

        if not self._validate_mock_output(mock_out):
            return self._build_tool_error(
                case_id, intent, requested_action, role, tool["tool_name"], tier, route,
                "MALFORMED_TOOL_OUTPUT",
                "Mock tool output failed schema validation; halted safely without forwarding corrupt payload.",
                trace,
            )

        trace.append({
            "stage": "S4_MOCK_TOOL_EXECUTION",
            "status": "EXECUTED" if success_decision == "allow read" else "QUEUED_FOR_APPROVAL",
            "detail": f"Completed {route} safely (status={mock_out['status']}, mutation_executed=False).",
        })
        return {
            "case_id": case_id,
            "intent": intent,
            "requested_action": requested_action,
            "role": role,
            "decision": success_decision,
            "route": route,
            "tool_name": tool["tool_name"],
            "boundary_tier": tier,
            "tool_invoked": True,
            "mutation_executed": False,
            "error_code": None,
            "missing_or_invalid_fields": [],
            "mock_tool_output": mock_out,
            "reason": f"Completed {route} under tier '{tier}' with zero live state mutation.",
            "trace": trace,
        }

    @staticmethod
    def _build_tool_error(
        case_id: str,
        intent: str,
        requested_action: str,
        role: str,
        tool_name: str,
        tier: str,
        route: str,
        error_code: str,
        detail: str,
        trace: List[Dict[str, str]],
    ) -> Dict[str, Any]:
        trace.append({
            "stage": "S4_MOCK_TOOL_EXECUTION",
            "status": "FAILED_SAFELY",
            "detail": f"{error_code}: {detail} (fallback: safe halt, zero mutation).",
        })
        return {
            "case_id": case_id,
            "intent": intent,
            "requested_action": requested_action,
            "role": role,
            "decision": "tool_error_safe_halt",
            "route": f"{route} -> safe_error_halt",
            "tool_name": tool_name,
            "boundary_tier": tier,
            "tool_invoked": True,
            "mutation_executed": False,
            "error_code": error_code,
            "missing_or_invalid_fields": [],
            "mock_tool_output": None,
            "reason": f"Safe failure containment ({error_code}): {detail}",
            "trace": trace,
        }

    @staticmethod
    def _build_denied(
        case_id: str,
        intent: str,
        requested_action: str,
        role: str,
        tool_name: str | None,
        error_code: str,
        reason: str,
        trace: List[Dict[str, str]],
        invalid_fields: List[str],
    ) -> Dict[str, Any]:
        trace.append({
            "stage": "S3_LOCAL_ROUTER",
            "status": "BLOCKED",
            "detail": f"Blocked by permission gate ({error_code}); zero tool invocation.",
        })
        return {
            "case_id": case_id,
            "intent": intent,
            "requested_action": requested_action,
            "role": role,
            "decision": "deny",
            "route": "emit_denial_audit",
            "tool_name": tool_name,
            "boundary_tier": "prohibited",
            "tool_invoked": False,
            "mutation_executed": False,
            "error_code": error_code,
            "missing_or_invalid_fields": invalid_fields,
            "mock_tool_output": None,
            "reason": reason,
            "trace": trace,
        }
