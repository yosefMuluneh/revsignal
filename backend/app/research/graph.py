from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.research.providers import SearchProvider, SearchProviderError
from app.research.queries import build_research_queries
from app.research.schemas import SourceResult


@dataclass(frozen=True)
class ResearchExecutionBudget:
    """Hard limits applied before and during external search execution."""

    max_queries: int
    results_per_query: int
    max_parallel_queries: int
    max_total_candidates: int

    def __post_init__(self) -> None:
        if (
            min(
                self.max_queries,
                self.results_per_query,
                self.max_parallel_queries,
                self.max_total_candidates,
            )
            < 1
        ):
            raise ValueError("Research execution budget values must all be positive.")
        if (
            self.max_queries > 4
            or self.results_per_query > 20
            or self.max_parallel_queries > 4
            or self.max_total_candidates > 80
        ):
            raise ValueError("Research execution budget exceeds the supported hard limits.")


class ResearchGraphEvent(TypedDict):
    event_type: str
    message: str
    payload: dict[str, int]


class SearchCandidate(TypedDict):
    query: str
    position: int
    result: SourceResult


class ResearchGraphState(TypedDict, total=False):
    company_name: str
    domain: str | None
    objective: str
    budget: ResearchExecutionBudget
    queries: list[str]
    candidates: list[SearchCandidate]
    successful_queries: int
    failed_queries: int
    execution_events: list[ResearchGraphEvent]


class ResearchPlanError(ValueError):
    """The generated research plan violates an execution policy."""


def validate_research_plan(queries: list[str], budget: ResearchExecutionBudget) -> list[str]:
    """Normalize and validate a plan against hard query-count and input-size limits."""
    if not queries:
        raise ResearchPlanError("Research planner produced no queries.")
    if len(queries) > budget.max_queries:
        raise ResearchPlanError("Research plan exceeds the configured query budget.")

    normalized: list[str] = []
    seen: set[str] = set()
    for query in queries:
        candidate = " ".join(query.split())
        if not candidate:
            raise ResearchPlanError("Research plan contains a blank query.")
        if len(candidate) > 3000:
            raise ResearchPlanError("Research plan contains a query longer than 3000 characters.")
        identity = candidate.casefold()
        if identity in seen:
            raise ResearchPlanError("Research plan contains duplicate queries.")
        seen.add(identity)
        normalized.append(candidate)
    return normalized


def build_research_graph(
    provider: SearchProvider,
    budget: ResearchExecutionBudget,
):
    """Build one deterministic graph with bounded parallel provider calls."""

    def plan_node(state: ResearchGraphState) -> dict[str, Any]:
        active_budget = state.get("budget", budget)
        queries = build_research_queries(
            state["company_name"],
            state.get("domain"),
            state["objective"],
            active_budget.max_queries,
        )
        return {
            "queries": queries,
            "execution_events": [
                {
                    "event_type": "plan_created",
                    "message": "Deterministic research plan created.",
                    "payload": {"query_count": len(queries)},
                }
            ],
        }

    def policy_node(state: ResearchGraphState) -> dict[str, Any]:
        active_budget = state.get("budget", budget)
        queries = validate_research_plan(state.get("queries", []), active_budget)
        return {
            "queries": queries,
            "execution_events": state.get("execution_events", [])
            + [
                {
                    "event_type": "plan_validated",
                    "message": "Research plan passed execution policy checks.",
                    "payload": {"query_count": len(queries)},
                }
            ],
        }

    def retrieve_node(state: ResearchGraphState) -> dict[str, Any]:
        queries = state["queries"]
        active_budget = state.get("budget", budget)

        def search_one(query: str) -> tuple[str, list[SourceResult], bool]:
            try:
                results = provider.search(query, active_budget.results_per_query)
                return query, results[: active_budget.results_per_query], False
            except SearchProviderError:
                return query, [], True

        # executor.map preserves plan order, so persisted source ordering remains
        # deterministic even though provider requests execute concurrently.
        with ThreadPoolExecutor(
            max_workers=min(active_budget.max_parallel_queries, len(queries)),
            thread_name_prefix="revsignal-search",
        ) as executor:
            outcomes = list(executor.map(search_one, queries))

        candidates: list[SearchCandidate] = []
        successful_queries = 0
        failed_queries = 0
        for query, results, failed in outcomes:
            if failed:
                failed_queries += 1
                continue
            successful_queries += 1
            for position, result in enumerate(results, start=1):
                if len(candidates) >= active_budget.max_total_candidates:
                    break
                candidates.append(
                    {
                        "query": query,
                        "position": result.position or position,
                        "result": result,
                    }
                )

        return {
            "candidates": candidates,
            "successful_queries": successful_queries,
            "failed_queries": failed_queries,
            "execution_events": state.get("execution_events", [])
            + [
                {
                    "event_type": "search_completed",
                    "message": "Bounded parallel research retrieval completed.",
                    "payload": {
                        "successful_queries": successful_queries,
                        "failed_queries": failed_queries,
                        "candidate_count": len(candidates),
                    },
                }
            ],
        }

    workflow = StateGraph(ResearchGraphState)
    workflow.add_node("plan", plan_node)
    workflow.add_node("validate_plan", policy_node)
    workflow.add_node("retrieve", retrieve_node)
    workflow.add_edge(START, "plan")
    workflow.add_edge("plan", "validate_plan")
    workflow.add_edge("validate_plan", "retrieve")
    workflow.add_edge("retrieve", END)
    return workflow.compile()
