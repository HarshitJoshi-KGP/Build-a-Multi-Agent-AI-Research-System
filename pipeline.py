"""Research pipeline: search -> read -> write -> critique -> revise.

The Streamlit app and the CLI both use these stage functions, so they share
one set of prompts and one revision policy.
"""
import re

from agents import (
    build_critic_chain,
    build_reader_agent,
    build_reviser_chain,
    build_search_agent,
    build_writer_chain,
)

TARGET_SCORE = 8    # reports scoring below this are revised
MAX_REVISIONS = 2   # upper bound on extra LLM calls


def _final_text(agent_result: dict) -> str:
    """Text of an agent's last message (content may be a string or blocks)."""
    content = agent_result["messages"][-1].content
    if isinstance(content, str):
        return content
    return "".join(
        block if isinstance(block, str) else block.get("text", "") for block in content
    )


# ── Stages ───────────────────────────────────────────────────────────────────
def run_search(topic: str) -> str:
    return _final_text(build_search_agent().invoke({
        "messages": [(
            "user",
            f"Find recent, reliable and detailed information about: {topic}\n\n"
            f"List each useful source with its title, full URL and key facts.",
        )]
    }))


def run_reader(topic: str, search_results: str) -> str:
    return _final_text(build_reader_agent().invoke({
        "messages": [(
            "user",
            f"Based on the following search results about '{topic}', "
            f"pick the 2-3 most relevant and diverse URLs and scrape each one "
            f"for deeper content. Combine the scraped content into one response, "
            f"keeping the URL next to the facts it supports.\n\n"
            f"Search Results:\n{search_results}",
        )]
    }))


def combine_research(search_results: str, scraped_content: str) -> str:
    return (
        f"SEARCH RESULTS:\n{search_results}\n\n"
        f"DETAILED SCRAPED CONTENT:\n{scraped_content}"
    )


def run_writer(topic: str, research: str) -> str:
    return build_writer_chain().invoke({"topic": topic, "research": research})


def run_reviser(topic: str, research: str, report: str, feedback: str) -> str:
    return build_reviser_chain().invoke({
        "topic": topic, "research": research, "report": report, "feedback": feedback,
    })


# ── Critique and revision policy ─────────────────────────────────────────────
def parse_score(feedback: str) -> float | None:
    """Read 'Score: X/10' from the critique. None if missing or out of range."""
    match = re.search(r"score\W*(\d+(?:\.\d+)?)\s*/\s*10\b", feedback, re.IGNORECASE)
    if not match:
        return None
    score = float(match.group(1))
    return score if score <= 10 else None


def review(report: str) -> dict:
    feedback = build_critic_chain().invoke({"report": report})
    return {"report": report, "feedback": feedback, "score": parse_score(feedback)}


def needs_revision(versions: list[dict]) -> bool:
    """Revise while the latest score is below target and budget remains."""
    score = versions[-1]["score"]
    return score is not None and score < TARGET_SCORE and len(versions) <= MAX_REVISIONS


def best_version(versions: list[dict]) -> dict:
    """Highest-scoring draft, so a revision that scores worse is discarded."""
    return max(versions, key=lambda v: -1 if v["score"] is None else v["score"])


# ── Full run (CLI) ───────────────────────────────────────────────────────────
def run_research_pipeline(topic: str) -> dict:
    print("[1/4] Searching ...")
    search_results = run_search(topic)

    print("[2/4] Reading top sources ...")
    scraped_content = run_reader(topic, search_results)
    research = combine_research(search_results, scraped_content)

    print("[3/4] Writing report ...")
    report = run_writer(topic, research)

    print("[4/4] Reviewing ...")
    versions = [review(report)]
    while needs_revision(versions):
        last = versions[-1]
        print(f"      scored {last['score']:g}/10, revising ...")
        versions.append(review(run_reviser(topic, research, last["report"], last["feedback"])))

    best = best_version(versions)
    return {
        "search_results": search_results,
        "scraped_content": scraped_content,
        "report": best["report"],
        "feedback": best["feedback"],
        "score": best["score"],
        "scores": [v["score"] for v in versions],
    }


if __name__ == "__main__":
    result = run_research_pipeline(input("Enter a research topic: ").strip())
    print("\n" + result["report"])
    print("\n--- Critique ---\n" + result["feedback"])
    print("\nScores by draft:", result["scores"])
