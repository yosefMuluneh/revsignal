from threading import Lock
from time import sleep

import pytest

from app.research.graph import (
    ResearchExecutionBudget,
    ResearchPlanError,
    build_research_graph,
    validate_research_plan,
)
from app.research.providers import SearchProviderError
from app.research.queries import build_research_queries
from app.research.schemas import SourceResult


class FakeProvider:
    name = "fake"

    def __init__(self, *, fail_queries: set[str] | None = None):
        self.fail_queries = fail_queries or set()
        self.active = 0
        self.peak_active = 0
        self.lock = Lock()
        self.calls: list[str] = []

    def search(self, query: str, limit: int) -> list[SourceResult]:
        with self.lock:
            self.active += 1
            self.peak_active = max(self.peak_active, self.active)
            self.calls.append(query)
        try:
            sleep(0.03)
            if query in self.fail_queries:
                raise SearchProviderError("provider unavailable")
            return [
                SourceResult(
                    url=f"https://example.org/{index}",
                    title=f"Result {index}",
                    snippet=f"Evidence result {index}.",
                    position=index,
                )
                for index in range(1, limit + 1)
            ]
        finally:
            with self.lock:
                self.active -= 1


def budget(**overrides) -> ResearchExecutionBudget:
    values = {
        "max_queries": 4,
        "results_per_query": 3,
        "max_parallel_queries": 2,
        "max_total_candidates": 5,
    }
    values.update(overrides)
    return ResearchExecutionBudget(**values)


def initial_state() -> dict:
    return {
        "company_name": "Example Inc",
        "domain": "example.com",
        "objective": "recent product launches and expansion",
        "budget": budget(),
    }


def test_plan_validation_normalizes_and_rejects_duplicate_or_blank_queries() -> None:
    assert validate_research_plan(["  Example launch  ", "Example expansion"], budget()) == [
        "Example launch",
        "Example expansion",
    ]
    with pytest.raises(ResearchPlanError, match="blank"):
        validate_research_plan(["Example launch", "  "], budget())
    with pytest.raises(ResearchPlanError, match="duplicate"):
        validate_research_plan(["Example launch", " example LAUNCH "], budget())
    with pytest.raises(ResearchPlanError, match="query budget"):
        validate_research_plan(["one", "two", "three"], budget(max_queries=2))
    with pytest.raises(ValueError, match="positive"):
        budget(max_total_candidates=0)
    with pytest.raises(ValueError, match="hard limits"):
        budget(max_parallel_queries=5)
    with pytest.raises(ResearchPlanError, match="2000 characters"):
        validate_research_plan(["x" * 3001], budget())


def test_graph_retrieves_in_parallel_but_preserves_plan_order_and_budget() -> None:
    provider = FakeProvider()
    graph = build_research_graph(provider, budget())

    result = graph.invoke(initial_state(), config={"recursion_limit": 8})

    assert result["successful_queries"] == len(result["queries"])
    assert result["failed_queries"] == 0
    assert len(result["candidates"]) == 5
    assert provider.peak_active == 2
    assert [candidate["query"] for candidate in result["candidates"]] == [
        result["queries"][0],
        result["queries"][0],
        result["queries"][0],
        result["queries"][1],
        result["queries"][1],
    ]
    assert [event["event_type"] for event in result["execution_events"]] == [
        "plan_created",
        "plan_validated",
        "search_completed",
    ]


def test_graph_preserves_successful_queries_when_some_provider_calls_fail() -> None:
    state = initial_state()
    queries = build_research_queries(
        state["company_name"], state["domain"], state["objective"], budget().max_queries
    )
    provider = FakeProvider(fail_queries={queries[0]})
    graph = build_research_graph(provider, budget(max_total_candidates=20))

    result = graph.invoke(state, config={"recursion_limit": 8})

    assert result["successful_queries"] == len(result["queries"]) - 1
    assert result["failed_queries"] == 1
    assert result["candidates"]


def test_graph_returns_empty_candidates_when_all_provider_calls_fail() -> None:
    state = initial_state()
    queries = build_research_queries(
        state["company_name"], state["domain"], state["objective"], budget().max_queries
    )
    provider = FakeProvider(fail_queries=set(queries))
    graph = build_research_graph(provider, budget())

    result = graph.invoke(state, config={"recursion_limit": 8})

    assert result["successful_queries"] == 0
    assert result["failed_queries"] == len(result["queries"])
    assert result["candidates"] == []



def test_graph_exposes_the_expected_single_workflow_nodes() -> None:
    graph = build_research_graph(FakeProvider(), budget())

    assert {"plan", "validate_plan", "retrieve"}.issubset(graph.get_graph().nodes)
