# ForgeAI Demonstration Guide

All supplied corpora are **SAMPLE DATA ONLY**. HR material is not an official employee policy. Procurement stock and prices are illustrative records, not a supplier quote or live inventory.

## Prepare the sample knowledge bases

Start the backend and frontend after applying reviewed migrations to a separately provisioned local database. In Knowledge Base, create:

1. `HR Sample Policies` and upload `backend/data/demo_sources/hr_sample_leave_policy.pdf`, `hr_sample_attendance_policy.pdf`, and `hr_sample_employee_handbook.pdf`.
2. `Ship-Spare Sample Catalog` and upload `ship_spare_parts.csv`, `supplier_sample_alpha.pdf`, `supplier_sample_beta.pdf`, and `supplier_sample_gamma.pdf`.

Wait for every upload to show Indexed. Use the knowledge search field to inspect retrieval before creating an agent.

## Use the normal ForgeAI pipeline

For each knowledge base:

1. Open Create Agent. Write a brief naming the intended audience, supported tasks, limitations and escalation behavior; select the sample base.
2. Answer generated clarification questions and review the structured specification.
3. Review the evidence-based grounding result. A warning requires explicit acknowledgement; a blocked critical requirement cannot be generated safely.
4. Generate the declarative agent. Check the Agent Library definition/version and open its generic chat.
5. In Evaluations, generate a suite (minimum 20 cases) and run it. The run is queued in-process; refresh/select the run to inspect cases. Ollama must be available for case generation, chat and LLM judging.
6. Inspect the actual report and failed cases. Optionally run Optimization, capped at three iterations, then compare the persisted runs and versions.
7. Test generic chat with supported and unsupported questions. Confirm citations point to the uploaded sample files and unsupported requests receive a refusal or escalation.

## Example questions

HR: annual leave accrual, advance notice, core hours, reporting an absence, security incident escalation, or a request for an individual employee's leave balance (should not be inferred from policy documents).

Procurement: search a listed part number, request recorded stock from the sample CSV, compare sample supplier catalogs, ask for a live quote or current stock beyond the records (should be identified as unsupported).

Do not treat generated evaluation scores as proof of suitability for real HR or procurement decisions. The judge estimate is labeled separately from deterministic checks; inspect failed cases and citations.
