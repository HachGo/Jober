"""LLM "detail mode" extraction (develop.md §6 step 4-5)."""

import re
from datetime import date
from importlib import resources
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from jobget.core.llm import LLMClient, LLMResult

PROMPT_VERSION = "extract_detail_v3"
MAX_PAGE_CHARS = 12_000


def load_prompt(version: str = PROMPT_VERSION) -> str:
    return resources.files("jobget.prompts").joinpath(f"{version}.md").read_text("utf-8")


def _none_if_blank(v: Any) -> Any:
    if isinstance(v, str) and v.strip().lower() in ("", "null", "none", "n/a", "面议"):
        return None
    return v


class JobExtraction(BaseModel):
    company: str | None = None
    title: str | None = None
    job_type: Literal["intern", "fulltime"] | None = None
    cities: list[str] = Field(default_factory=list)
    degree: Literal["bachelor", "master", "phd", "any"] | None = None
    grad_years: tuple[int, int] | None = None
    deadline: date | None = None
    description: str | None = None
    requirements: list[str] = Field(default_factory=list)
    apply_url: str | None = None
    salary: str | None = None
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)

    @field_validator("company", "title", "description", "salary", "apply_url", mode="before")
    @classmethod
    def _blank(cls, v: Any) -> Any:
        return _none_if_blank(v)

    @field_validator("job_type", "degree", mode="before")
    @classmethod
    def _enum_blank(cls, v: Any) -> Any:
        v = _none_if_blank(v)
        return v.strip().lower() if isinstance(v, str) else v

    @field_validator("cities", mode="before")
    @classmethod
    def _cities(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            v = re.split(r"[,，、/;；\s]+", v)
        out: list[str] = []
        for c in v:
            c = str(c).strip()
            c = re.sub(r"(市|特别行政区)$", "", c)
            if c and c not in out:
                out.append(c)
        return out

    @field_validator("requirements", mode="before")
    @classmethod
    def _reqs(cls, v: Any) -> list[str]:
        if v is None:
            return []
        if isinstance(v, str):
            v = [ln for ln in v.splitlines()]
        return [str(x).strip() for x in v if str(x).strip()]

    @field_validator("grad_years", mode="before")
    @classmethod
    def _years(cls, v: Any) -> Any:
        v = _none_if_blank(v)
        if v is None:
            return None
        if isinstance(v, int):
            return (v, v)
        if isinstance(v, list | tuple):
            years = [y for y in v if isinstance(y, int)]
            if not years:
                return None
            return (min(years), max(years))  # [2027, null] -> (2027, 2027)
        return None

    @field_validator("grad_years")
    @classmethod
    def _years_sane(cls, v: tuple[int, int] | None) -> tuple[int, int] | None:
        if v is None:
            return None
        lo, hi = sorted(v)
        if not (2000 <= lo <= hi <= 2100):
            return None
        return (lo, hi)

    @field_validator("deadline", mode="before")
    @classmethod
    def _deadline(cls, v: Any) -> Any:
        v = _none_if_blank(v)
        if isinstance(v, str):
            m = re.fullmatch(r"\s*(\d{4})[-/.年](\d{1,2})[-/.月](\d{1,2})日?\s*", v)
            if not m:
                return None  # partial or malformed date: treat as unknown, never guess
            try:
                return date(int(m[1]), int(m[2]), int(m[3]))
            except ValueError:
                return None
        return v

    @field_validator("apply_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return v if v and re.match(r"https?://", v) else None


def build_user_message(text: str, url: str, card: str | None = None) -> str:
    text = text[:MAX_PAGE_CHARS]
    # Neutralize a closing tag inside the page so it cannot end the data block early.
    text = text.replace("</page>", "</ page>")
    msg = f"Page URL: {url}\n<page>\n{text}\n</page>"
    if card:
        card = card[:1500].replace("</list_entry>", "</ list_entry>")
        msg += f"\n<list_entry>\n{card}\n</list_entry>"
    return msg


def extract_detail(
    llm: LLMClient,
    text: str,
    url: str,
    prompt_version: str = PROMPT_VERSION,
    card: str | None = None,
) -> tuple[JobExtraction, LLMResult]:
    """card: what the job list showed for this posting (card text or its data record)."""
    result = llm.json(load_prompt(prompt_version), build_user_message(text, url, card))
    return JobExtraction.model_validate(result.data), result
