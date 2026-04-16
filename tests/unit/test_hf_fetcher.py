"""Unit tests for HfPaperFetcherTool with mocked HfApi."""

from unittest.mock import MagicMock, patch

import pytest

from tools.hf_paper_fetcher import HfFetchArgs, HfPaperFetcherTool


def _make_mock_paper(paper_id: str, title: str, upvotes: int = 10):
    paper = MagicMock()
    paper.id = paper_id
    paper.title = title
    paper.authors = [MagicMock(name="Author One")]
    paper.summary = "This is an abstract."
    paper.upvotes = upvotes
    paper.publishedAt = "2026-04-16"
    return paper


@pytest.fixture
def mock_hf_api():
    with patch("tools.hf_paper_fetcher.HfApi") as mock_cls:
        api = MagicMock()
        api.list_daily_papers.return_value = [
            _make_mock_paper("2604.00001", "Paper A", upvotes=50),
            _make_mock_paper("2604.00002", "Paper B", upvotes=20),
        ]
        mock_cls.return_value = api
        yield api


@pytest.mark.asyncio
async def test_daily_fetch_returns_papers(mock_hf_api):
    tool = HfPaperFetcherTool()
    args = HfFetchArgs(granularity="daily", date_ref="2026-04-16")
    result = await tool._execute(args)

    assert result.total_count == 2
    assert result.granularity == "daily"
    assert result.papers[0]["id"] == "2604.00001"
    mock_hf_api.list_daily_papers.assert_called_once_with(
        sort="publishedAt", limit=50, date="2026-04-16"
    )


@pytest.mark.asyncio
async def test_weekly_fetch_passes_correct_param(mock_hf_api):
    tool = HfPaperFetcherTool()
    args = HfFetchArgs(granularity="weekly", date_ref="2026-W15")
    await tool._execute(args)
    call_kwargs = mock_hf_api.list_daily_papers.call_args.kwargs
    assert "week" in call_kwargs
    assert "date" not in call_kwargs


@pytest.mark.asyncio
async def test_normalize_caps_abstract(mock_hf_api):
    long_abstract_paper = _make_mock_paper("2604.00003", "Long Paper")
    long_abstract_paper.summary = "x" * 5000
    mock_hf_api.list_daily_papers.return_value = [long_abstract_paper]

    tool = HfPaperFetcherTool()
    args = HfFetchArgs(granularity="daily", date_ref="2026-04-16")
    result = await tool._execute(args)
    assert len(result.papers[0]["abstract"]) <= 2000
