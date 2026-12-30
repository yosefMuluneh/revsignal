# RevSignal — Product Vision

> **Product:** Autonomous Market & Revenue Intelligence Platform  
> **Positioning:** Hybrid market intelligence + revenue intelligence  
> **Ambition:** Flagship, production-minded AI/agent engineering portfolio project  
> **Status:** Blueprint approved; implementation has not started beyond the secure foundation on `main`.

## 1. Product thesis

RevSignal turns a research question about a company, competitor, market, or industry into an auditable intelligence workflow. It does not simply summarize search results or behave as a generic chatbot. It plans research, gathers bounded evidence, checks support and contradictions, extracts business signals, develops opportunity hypotheses, and produces recommendations that a human can inspect and act on.

**Core principle: research first, verify evidence, reason over verified information, recommend actionable opportunities.**

## 2. Target users and jobs

- **Revenue / business development teams:** understand target accounts, buying signals, expansion triggers, and relevant outreach angles.
- **Market / competitive intelligence analysts:** monitor competitors, product launches, partnerships, investments, expansions, and market changes.
- **Founders and operators:** investigate markets and companies before making commercial decisions.

Primary job: “Investigate this company or market for this objective, show me what the evidence supports, explain what is uncertain, and identify the most useful next actions.”

## 3. Main user journey

1. Create a research request for a company, market, competitor, or industry.
2. RevSignal proposes a bounded research plan and explains what it intends to investigate.
3. The workflow searches and retrieves sources through approved provider tools.
4. It normalizes sources, extracts evidence, and records provenance.
5. It verifies claim support, identifies contradictions, and measures evidence sufficiency.
6. If evidence is weak, it performs a limited targeted follow-up; otherwise it synthesizes.
7. It produces a structured intelligence report, business signals, opportunity hypotheses, and recommended actions.
8. The user inspects evidence, source quality, agent execution, costs, and evaluation information.

No external action such as sending email or writing to a CRM occurs without a later, explicit human approval feature. Automatic outbound actions are out of scope for the initial release.

## 4. Product surfaces

| Surface | Purpose |
|---|---|
| Intelligence Command Center | Overview of research activity, important signals, opportunities, and recent reports |
| Research Workspace | Submit objectives, inspect plans, monitor runs, and revisit investigations |
| Agent Control Room | Inspect graph execution, node status, tool calls, retries, budgets, and failures |
| Evidence Explorer | Trace every material claim to source passages, retrieval metadata, and verification outcomes |
| Signal Intelligence | Browse categorized company and market events with evidence and temporal context |
| Opportunity Intelligence | Review prioritized hypotheses, rationale, confidence, evidence, and suggested next steps |
| Reports | Read, compare, export, and revisit structured intelligence reports |
| Evaluation & Observability | Inspect traces, latency, token usage, estimated cost, evaluation scores, and regressions |

These surfaces should be implemented as real product workflows, not static dashboard decoration. Progress indicators and agent traces must be driven by persisted execution events.

## 5. Intelligence semantics

Every output must distinguish:

- **Observed evidence:** a passage or data point captured from a named source.
- **Candidate signal:** a structured event extracted from evidence but not yet fully verified.
- **Verified claim:** a claim that passes explicit support and provenance checks.
- **Inference / hypothesis:** analytical reasoning derived from verified claims; never presented as a sourced fact.
- **Unknown / conflicting:** information that is missing, stale, ambiguous, or contradicted.

Confidence values must have documented meaning and must not be presented as calibrated probabilities unless they have been calibrated and evaluated.

## 6. Product quality attributes

- Evidence provenance from report claim back to evidence and source.
- Bounded autonomy: explicit iteration, tool-call, time, token, and cost budgets.
- Reproducible runs with persisted inputs, outputs, versions, and execution events.
- Honest uncertainty, contradiction handling, and safe abstention.
- Human control over consequential external actions.
- Tenant/workspace data isolation before multi-user public release.
- Accessible, responsive, high-density interface with useful empty, loading, partial, and failure states.
- Operational transparency: execution status, provider failures, latency, usage, and cost.

## 7. Visual direction

A premium enterprise intelligence workstation: dark charcoal foundation, restrained blue/violet accents, strong typography, dense but readable data layouts, purposeful charts, clear hierarchy, and subtle motion. Mobile layouts remain usable, but desktop is the primary analysis environment. Visual polish must reinforce information clarity rather than disguise missing functionality.

## 8. Explicit non-goals

- A generic chat wrapper around an LLM.
- Unbounded autonomous browsing or unrestricted shell execution.
- Multi-agent swarms without demonstrated measurable benefit.
- Microservices or Kubernetes for a single-product early deployment.
- A vector database added for résumé value rather than retrieval need.
- Automatically sending outreach or making CRM changes in the initial product.
- Fake agent activity, fabricated metrics, or unsupported business claims.

## 9. Demonstration standard

A strong end-to-end demo should start with a realistic company or market research objective and show: a proposed plan, bounded execution, retrieved sources, extracted and verified evidence, at least one meaningful signal, an opportunity hypothesis with explicit rationale, a report with traceable citations, and a view of the actual execution trace and usage. If a stage cannot support a claim, the product must say so.
