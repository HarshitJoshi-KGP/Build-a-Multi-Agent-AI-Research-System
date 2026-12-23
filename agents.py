from functools import lru_cache

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

from tools import web_search, scrape_url

# ----------------------------------------------------
# Load Environment Variables
# ----------------------------------------------------
load_dotenv()

# ----------------------------------------------------
# LLMs (created on first use, so importing this module needs no API keys)
# ----------------------------------------------------
@lru_cache(maxsize=1)
def get_agent_llm():
    """Gemini Flash-Lite: drives the tool-calling search and reader agents."""
    return ChatGoogleGenerativeAI(model="gemini-flash-lite-latest", temperature=0)


@lru_cache(maxsize=1)
def get_writer_llm():
    """Gemini Flash: writes, critiques and revises the report."""
    # If Flash is slow, busy or over its limit, switch to Flash-Lite instead of hanging.
    backup = ChatGoogleGenerativeAI(
        model="gemini-flash-lite-latest", temperature=0.3, timeout=120, max_retries=2
    )
    return ChatGoogleGenerativeAI(
        model="gemini-flash-latest", temperature=0.3, timeout=60, max_retries=1
    ).with_fallbacks([backup])


# ----------------------------------------------------
# Agents
# ----------------------------------------------------
def build_search_agent():
    return create_agent(model=get_agent_llm(), tools=[web_search])


def build_reader_agent():
    return create_agent(model=get_agent_llm(), tools=[scrape_url])


# ----------------------------------------------------
# Writer Chain
# ----------------------------------------------------
writer_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an expert research writer. Write clear, structured and insightful reports.",
        ),
        (
            "human",
            """Write a detailed research report on the topic below.

Topic:
{topic}

Research Gathered:
{research}

Structure the report as:
# Introduction
# Key Findings
(Minimum 3 detailed points)
# Conclusion
# Sources
(List every URL found in the research)

The report should be factual, detailed, professional, and easy to read.
""",
        ),
    ]
)


def build_writer_chain():
    return writer_prompt | get_writer_llm() | StrOutputParser()

# ----------------------------------------------------
# Critic Chain
# ----------------------------------------------------
critic_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an expert research reviewer. Critically evaluate reports and provide actionable feedback.",
        ),
        (
            "human",
            """Review the following report.

Report:
{report}

Respond ONLY in this format:
Score: X/10
Strengths:
- Point 1
- Point 2
Areas to Improve:
- Point 1
- Point 2
One-line Verdict:
Your final opinion.
""",
        ),
    ]
)


def build_critic_chain():
    return critic_prompt | get_writer_llm() | StrOutputParser()


# ----------------------------------------------------
# Reviser Chain (acts on the critic's feedback)
# ----------------------------------------------------
reviser_prompt = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are an expert research writer revising your own report after peer review.",
        ),
        (
            "human",
            """Revise the report below so that it addresses the reviewer's feedback.

Topic:
{topic}

Research Gathered:
{research}

Current Report:
{report}

Reviewer Feedback:
{feedback}

Rules:
- Fix every point under "Areas to Improve" that the research supports.
- Use only facts and URLs found in the research. If the research cannot answer
  a point, state that limitation in the report instead of inventing details.
- Keep the same section structure, including # Sources.
- Return only the full revised report.
""",
        ),
    ]
)


def build_reviser_chain():
    return reviser_prompt | get_writer_llm() | StrOutputParser()
