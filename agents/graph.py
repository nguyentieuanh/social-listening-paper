from langgraph.graph import END, StateGraph

from agents.guards import should_repair, should_stop
from agents.nodes import analyzer, composer, critic, executor, planner, post_analyzer, scorer
from agents.state import AgentState
from core.config import get_settings


def build_graph(settings=None):
    if settings is None:
        settings = get_settings()

    g: StateGraph = StateGraph(AgentState)

    g.add_node("planner", planner.run)
    g.add_node("executor", executor.run)
    g.add_node("scorer", scorer.run)
    g.add_node("analyzer", analyzer.run)
    g.add_node("post_analyzer", post_analyzer.run)  # synthesizer + validator in parallel
    g.add_node("critic", critic.run)
    g.add_node("composer", composer.run)

    g.set_entry_point("planner")
    g.add_edge("planner", "executor")
    g.add_edge("executor", "scorer")

    g.add_conditional_edges(
        "scorer",
        should_stop,
        {
            "stop": END,
            "continue": "analyzer",
        },
    )
    g.add_edge("analyzer", "post_analyzer")
    g.add_edge("post_analyzer", "critic")
    g.add_conditional_edges(
        "critic",
        should_repair,
        {
            "repair": "executor",
            "pass": "composer",
            "stop": END,
        },
    )
    g.add_edge("composer", END)

    # LangGraph Postgres checkpointer is optional in dev (requires DB)
    try:
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

        checkpointer = AsyncPostgresSaver.from_conn_string(settings.database_url)
        return g.compile(checkpointer=checkpointer)
    except Exception:
        # Fall back to in-memory checkpointing for local dev without DB
        return g.compile()
