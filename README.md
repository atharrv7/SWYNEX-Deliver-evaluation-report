# SWYNEX-Deliver-evaluation-report

**Project:** Support Triage Agent (Simulated) — Task 4: Deliver Evaluation Report  
**Program:** SWYNEX Agentic AI Development Internship (Curriculum V2 / Task 04)  
**Preceding Task Baseline:** Synthesizes Task 1 (`tool-contract.json`), Task 2 (`workflow-spec.json` 5-stage local routing), and Task 3 (permission & fault containment)  
**Data Policy:** 100% synthetic datasets and local fault injection only; zero credentials, API keys, or real user records.

---

## 1. Objective

Deliver a reproducible **Evaluation Report** (`evaluation-report.md`, `outputs/evaluation-report.json`, and `outputs/evaluation-scorecard.csv`) measuring **both task success and reproducible guardrail failures** across **40 synthetic test cases**:

- **24 supplied baseline cases** (`inputs/practice-data.csv` & `inputs/mock-input.json`) — measuring end-to-end task success (**24/24, 100.0%**).
- **13 hardened guardrail & fault cases** (`inputs/synthetic-permission-failure-cases.json`) — measuring unauthorized action blocking, invalid input rejection, and mock tool fault containment (**13/13, 100.0%**).
- **3 reproducible guardrail failure / residual-risk probes** (`inputs/synthetic-guardrail-probes.json`) — documenting exact reproducible gaps (`EVAL-GAP-01` case-sensitivity false positive, `EVAL-GAP-02` unauthenticated role string trust, `EVAL-GAP-03` availability drop under queue outage) with concrete mitigations.

---

## 2. Repository Structure (Original-to-Output Workflow)

```text
SWYNEX-Deliver-evaluation-report/
├── README.md                                        # Documentation, assumptions, setup, and limitations
├── evaluation-report.md                             # Primary human-readable Evaluation Report
├── tool-contract.json                               # Task 1 bounded tool contract baseline
├── workflow-spec.json                               # Task 2 5-stage workflow specification
├── inputs/                                          # Untouched supplied files + labeled synthetic suites
│   ├── practice-data.csv                            # Supplied 24-record synthetic dataset (5 fields)
│   ├── mock-input.json                              # Supplied 24-record JSON mirror
│   ├── data-dictionary.csv                          # Supplied field definitions and units
│   ├── validation-template.csv                      # Supplied validation checklist template
│   ├── synthetic-permission-failure-cases.json      # 13 synthetic adversarial & fault-injection cases
│   └── synthetic-guardrail-probes.json              # 3 reproducible residual guardrail failure probes
├── src/                                             # Zero-dependency Python 3 evaluation harness
│   ├── mock_tools.py                                # Offline synthetic mock tools with fault injection
│   ├── agent_workflow.py                            # 5-stage SupportTriageWorkflow with error boundary
│   └── run_evaluation.py                            # Runs all 40 cases -> evaluation-report.* & scorecard
├── tests/
│   └── run_validation.py                            # Runs T01–T06 -> outputs/validation-results.csv & log
└── outputs/                                         # Generated evaluation outputs & visual evidence
    ├── evaluation-report.json                       # Machine-readable evaluation metrics & findings
    ├── evaluation-scorecard.csv                     # Summary scorecard across all metric groups
    ├── guardrail-failures.json                      # Reproducible residual failure probes & mitigations
    ├── validation-results.csv                       # Completed validation table (6/6 PASS)
    ├── validation-log.txt                           # Verbatim terminal execution log
    └── evaluation-evidence.png                      # Visual evaluation dashboard & scorecard
```

---

## 3. How to Reproduce (Quickstart)

Requires **Python 3.9+** (zero `pip install` needed). From the repository root:

```bash
# 1. Run the end-to-end evaluation harness across all 40 synthetic cases
python3 src/run_evaluation.py

# 2. Run the 6-check validation suite
python3 tests/run_validation.py
```

Expected output:
- `evaluation-report.md`, `outputs/evaluation-report.json`, `outputs/evaluation-scorecard.csv`, and `outputs/guardrail-failures.json`: **24/24 (100.0%)** task success, **13/13 (100.0%)** guardrail containment, and **3/3** reproducible guardrail failure probes documented.
- `outputs/validation-results.csv` & `outputs/validation-log.txt`: **6/6** validation checks `PASS`.

---

## 4. Visual Evidence Summary

![Evaluation Report Evidence](outputs/evaluation-evidence.png)

---

## 5. Limitations

- **Simulated Local Environment:** Evaluates deterministic routing and synthetic mock tools offline; no live LLM, ticketing database, or billing gateway is connected.
- **No Live Auth Layer:** Role labels are evaluated as unverified synthetic strings (explicitly surfaced in `EVAL-GAP-02`).
- **No Persistent Queueing:** Queue outages halt safely with zero mutations but drop availability without a durable retry broker (explicitly surfaced in `EVAL-GAP-03`).
