"""
Unified LLM Client Wrapper.
Centralizes LLM invocation logic for all agents, ensuring per-agent model selection,
uniform fallback, error handling, and logging.

Each agent gets its OWN provider + model based on LLMConfigManager profiles (Groq / OpenRouter).
"""
from typing import Any, Optional, Type
from loguru import logger
from pydantic import BaseModel

from app.agents import registry
from app.core.llm_config import LLMConfigManager


def _call_agent_llm(
    agent_name: str,
    system_prompt: str,
    user_content: str,
    response_model: Optional[Type[BaseModel]] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    provider: Optional[str] = None,
) -> Any:
    """
    Executes the LLM call using the per-agent model configuration from LLMConfigManager.
    
    Each agent gets its dedicated provider + model based on:
    1. Direct runtime override (provider argument)
    2. .env override (AGENT_<NAME>_PROVIDER / AGENT_<NAME>_MODEL)
    3. Default profile from llm_config.py
    4. Global fallback
    """
    agent_config = LLMConfigManager.get_agent_config(agent_name)
    active_provider = provider or agent_config["provider"]
    model = agent_config["model"]
    temp = temperature if temperature is not None else agent_config["temperature"]
    fallback_chain = agent_config["fallback_chain"]

    logger.info(
        f"[{agent_name}] Sending LLM request → provider={active_provider}, "
        f"model={model}, temp={temp}"
    )

    result = registry.call_llm(
        system_prompt=system_prompt,
        user_content=user_content,
        provider=active_provider,
        model=model,
        response_model=response_model,
        temperature=temp,
        fallback_chain=fallback_chain,
        max_tokens=max_tokens,
    )
    return result


def run_resume_analysis(
    system_prompt: str,
    user_content: str,
    response_model: Type[BaseModel],
    provider: Optional[str] = None,
) -> Any:
    """Executes Resume Analyzer LLM Agent."""
    return _call_agent_llm(
        agent_name="resume",
        system_prompt=system_prompt,
        user_content=user_content,
        response_model=response_model,
        provider=provider,
    )


def run_market_agent(
    system_prompt: str,
    user_content: str,
    response_model: Type[BaseModel],
    provider: Optional[str] = None,
) -> Any:
    """Executes Market Trends Enrichment Agent."""
    return _call_agent_llm(
        agent_name="market",
        system_prompt=system_prompt,
        user_content=user_content,
        response_model=response_model,
        provider=provider,
    )


def run_market_intelligence(
    system_prompt: str,
    user_content: str,
    response_model: Type[BaseModel],
    temperature: float = 0.2,
    provider: Optional[str] = None,
) -> Any:
    """Executes Search-based Market Intelligence Summary Agent."""
    return _call_agent_llm(
        agent_name="market_intelligence",
        system_prompt=system_prompt,
        user_content=user_content,
        response_model=response_model,
        temperature=temperature,
        provider=provider,
    )


def run_linkedin_strategy(
    system_prompt: str,
    user_content: str,
    response_model: Type[BaseModel]
) -> Any:
    """Executes LinkedIn Content Strategy Builder Agent."""
    return _call_agent_llm(
        agent_name="linkedin",
        system_prompt=system_prompt,
        user_content=user_content,
        response_model=response_model,
    )


def run_roadmap_structure(
    system_prompt: str,
    user_content: str,
    max_tokens: Optional[int] = None,
) -> Any:
    """Executes Roadmap Skeleton Generation Agent."""
    return _call_agent_llm(
        agent_name="roadmap_structure",
        system_prompt=system_prompt,
        user_content=user_content,
        max_tokens=max_tokens or 2500,
    )


def run_roadmap_details(
    system_prompt: str,
    user_content: str
) -> Any:
    """Executes Roadmap Enriched Details Batch Agent."""
    return _call_agent_llm(
        agent_name="roadmap_details",
        system_prompt=system_prompt,
        user_content=user_content,
    )


def run_career_synthesis(
    system_prompt: str,
    user_content: str,
    response_model: Optional[Type[BaseModel]] = None,
) -> Any:
    """Executes Career OS Executive Synthesis Agent."""
    return _call_agent_llm(
        agent_name="synthesis",
        system_prompt=system_prompt,
        user_content=user_content,
        response_model=response_model,
        temperature=0.3,
    )

