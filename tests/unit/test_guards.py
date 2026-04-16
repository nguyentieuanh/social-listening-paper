from unittest.mock import patch

import pytest

from agents.guards import should_repair, should_stop
from agents.state import AgentState
from core.schemas import PaperSignal
from datetime import date


def _base_state(**kwargs) -> AgentState:
    defaults = dict(
        query="test",
        user_id="u1",
        trace_id="t1",
        granularity="daily",
        date_ref="2026-04-16",
    )
    defaults.update(kwargs)
    return AgentState(**defaults)


def _paper() -> PaperSignal:
    return PaperSignal(
        paper_id="p1",
        title="T",
        authors=[],
        abstract="A",
        upvotes=10,
        published_at=date.today(),
        topics=["RL"],
        keywords=["GRPO"],
        novelty_score=0.5,
        upvote_score=2.3,
    )


class TestShouldStop:
    def test_stop_when_max_steps_exceeded(self):
        with patch("agents.guards.get_settings") as mock_settings:
            mock_settings.return_value.max_agent_steps = 5
            state = _base_state(step_count=5, scored_papers=[_paper()])
            assert should_stop(state) == "stop"

    def test_stop_when_no_scored_papers(self):
        with patch("agents.guards.get_settings") as mock_settings:
            mock_settings.return_value.max_agent_steps = 15
            state = _base_state(step_count=2, scored_papers=[])
            assert should_stop(state) == "stop"

    def test_continue_when_ok(self):
        with patch("agents.guards.get_settings") as mock_settings:
            mock_settings.return_value.max_agent_steps = 15
            state = _base_state(step_count=2, scored_papers=[_paper()])
            assert should_stop(state) == "continue"


class TestShouldRepair:
    def test_repair_when_needed_and_attempts_low(self):
        with patch("agents.guards.get_settings") as mock_settings:
            mock_settings.return_value.max_agent_steps = 15
            state = _base_state(step_count=5, needs_repair=True, repair_attempts=1)
            assert should_repair(state) == "repair"

    def test_pass_when_no_repair_needed(self):
        with patch("agents.guards.get_settings") as mock_settings:
            mock_settings.return_value.max_agent_steps = 15
            state = _base_state(step_count=5, needs_repair=False)
            assert should_repair(state) == "pass"

    def test_stop_when_max_steps(self):
        with patch("agents.guards.get_settings") as mock_settings:
            mock_settings.return_value.max_agent_steps = 5
            state = _base_state(step_count=5, needs_repair=True, repair_attempts=0)
            assert should_repair(state) == "stop"
