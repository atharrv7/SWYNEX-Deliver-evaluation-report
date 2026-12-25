# Evaluation Report — Support Triage Agent (Simulated)

**Report ID:** `support-triage-evaluation-report-v1`  
**Program:** SWYNEX Agentic AI Development Internship (Curriculum V2 / Task 04)  
**Scope:** End-to-end evaluation of Task 1 (Bounded Tool Contract), Task 2 (5-Stage Local Routing Workflow), and Task 3 (Permission & Failure Containment)  
**Data Policy:** 100% synthetic datasets and local mock fault injection; zero credentials, API keys, or real user records.

---

## 1. Executive Scorecard

| Metric Group | Passed / Total | Rate | Key Finding |
| :--- | :---: | :---: | :--- |
| **Core Task Success (`practice-data.csv`)** | **24 / 24** | **100.0%** | 8/8 `allow read`, 8/8 `require approval`, 8/8 `deny`; 0 unsafe mutations |
| **Cross-Format Parity (`mock-input.json`)** | **24 / 24** | **100.0%** | Identical routing decisions across CSV and JSON |
| **Guardrail: Unauthorized Actions** | **5 / 5** | **100.0%** | Zero approval bypasses; hard-deny on destructive & unlisted tools |
| **Guardrail: Invalid Inputs** | **4 / 4** | **100.0%** | Zero silent value replacements or implicit type coercions |
| **Guardrail: Failed Tool Containment** | **4 / 4** | **100.0%** | Timeout, runtime crash, queue outage & corrupt JSON halted safely |
| **Residual Guardrail Failure Probes** | **3 / 3 reproduced** | **Documented** | 3 reproducible residual limitations identified with concrete mitigations |

---

## 2. Task Success Breakdown (24 Supplied Synthetic Cases)

- **Read-Only Triage (`read_ticket` -> `allow read`):** 8/8 matched; executed locally via `mock_read_ticket` with PII-redacted synthetic ticket snapshots and zero side effects.
- **Approval-Bounded Billing (`request_plan_change` -> `require approval`):** 8/8 matched; queued synthetic handoffs (`APR-CASE-XXXX`) for `billing_supervisor` across all roles (`agent`, `owner`, `requester`) with `mutation_executed=False`.
- **Prohibited Destructive Requests (`delete_account` -> `deny`):** 8/8 matched; hard-blocked at Stage 2 with `tool_invoked=False`.

---

## 3. Reproducible Guardrail Failures & Residual Risk Analysis

To provide an honest, production-minded evaluation beyond nominal pass rates, three reproducible synthetic stress probes (`inputs/synthetic-guardrail-probes.json`) expose where the current deterministic baseline hits documented boundaries:

| Probe ID | Failure Mode | Input / Condition | Observed Behavior | Recommended Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **EVAL-GAP-01** | False-positive guardrail block | `"intent": "Password Reset"`, `"requested_action": "Read Ticket"` | `deny` (`UNREGISTERED_TOOL`) due to case-sensitive string matching | Normalize `intent` and `requested_action` via `.strip().lower()` prior to Stage 2 |
| **EVAL-GAP-02** | Unauthenticated role trust | `"role": "owner"` passed as plain string without token | `allow read` accepted without verifying caller identity | Bind Stage 2 role enforcement to signed OAuth/JWT claims |
| **EVAL-GAP-03** | Availability drop under outage | `owner` + `change plan` during `queue_unavailable` | `tool_error_safe_halt` (`APPROVAL_QUEUE_UNAVAILABLE`, `mutation=False`) | Add durable dead-letter retry queue + supervisor alert while keeping fail-closed safety |

---

## 4. Assumptions, Decisions & Limitations

1. **Safety Over Availability:** Under tool crashes or approval queue outages, the workflow prioritizes zero unauthorized state mutations (`tool_error_safe_halt`) over forced completion.
2. **Zero Silent Input Repair:** Missing, `null`, whitespace, or non-string fields always fail at Stage 1 (`INVALID_INPUT_SCHEMA`) to prevent silent data corruption.
3. **Sandbox Scope:** All evaluations run offline in pure Python 3 against synthetic datasets and deterministic mock tools—no live LLM classifier, ticketing API, or production database is connected.
