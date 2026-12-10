"""Hard rules -> SQL filters (develop.md §7, req MEM-2).

A hard rule is stored in memories.value as e.g.
    {"field": "city", "op": "in", "values": ["上海", "杭州"]}
Rules are enforced here, in code. The LLM only proposes them (POST /memories/parse);
anything it proposes that does not validate as a HardRule must be saved as a soft_pref.

Semantics, chosen so a rule is never broken (MEM-2):
- city in X        -> job lists at least one city in X. Jobs with no city are excluded.
- city not_in X    -> job has a city outside X ("no Beijing" hides Beijing-only jobs,
                      keeps "Beijing, Shanghai"). Jobs with no city are kept.
- company_type / company / job_type / degree in X -> value is in X; unknown value excluded.
- ... not_in X     -> value is not in X; unknown value kept.
- keyword_exclude  -> title contains none of the keywords (case-insensitive).
"""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import ColumnElement, Text, and_, exists, literal, not_, or_, select, true
from sqlalchemy.dialects.postgresql import ARRAY

from jobget.domain.models import Company, Job, Memory

RuleField = Literal["city", "company_type", "company", "job_type", "degree", "keyword_exclude"]


class HardRule(BaseModel):
    field: RuleField
    op: Literal["in", "not_in"] = "in"
    values: list[str] = Field(min_length=1, max_length=50)

    @field_validator("values")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        out = list(dict.fromkeys(s.strip() for s in v if s and s.strip()))
        if not out:
            raise ValueError("values must contain at least one non-empty string")
        return out

    @field_validator("op")
    @classmethod
    def _keyword_op(cls, v: str, info) -> str:  # type: ignore[no-untyped-def]
        if info.data.get("field") == "keyword_exclude" and v != "not_in":
            # keyword_exclude is inherently a "not"; normalize so stored rules are uniform.
            return "not_in"
        return v


def parse_rule(value: object) -> HardRule | None:
    try:
        return HardRule.model_validate(value)
    except ValidationError:
        return None


def _text_array(vals: list[str]) -> ColumnElement[list[str]]:
    # Columns are text[]; an untyped literal becomes varchar[] and && / <@ fail to match.
    return literal(vals, ARRAY(Text))


def _company_match(cond: ColumnElement[bool]) -> ColumnElement[bool]:
    return exists(select(Company.id).where(Company.id == Job.company_id, cond))


def _escape_like(s: str) -> str:
    return s.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def rule_clause(rule: HardRule) -> ColumnElement[bool]:
    vals = rule.values
    positive = rule.op == "in"
    match rule.field:
        case "city":
            arr = _text_array(vals)
            if positive:
                return Job.cities.overlap(arr)
            # Keep jobs with no city info, or with at least one city not excluded.
            return or_(
                Job.cities.is_(None),
                Job.cities == _text_array([]),
                not_(Job.cities.contained_by(arr)),
            )
        case "company_type":
            hit = _company_match(Company.type.in_(vals))
            return hit if positive else not_(hit)
        case "company":
            names = or_(Company.name.in_(vals), Company.aliases.overlap(_text_array(vals)))
            hit = _company_match(names)
            return hit if positive else not_(hit)
        case "job_type":
            return (
                Job.job_type.in_(vals)
                if positive
                else or_(Job.job_type.is_(None), Job.job_type.not_in(vals))
            )
        case "degree":
            return (
                Job.degree.in_(vals)
                if positive
                else or_(Job.degree.is_(None), Job.degree.not_in(vals))
            )
        case "keyword_exclude":
            return and_(
                *(
                    or_(
                        Job.title.is_(None),
                        not_(Job.title.ilike(f"%{_escape_like(k)}%", escape="\\")),
                    )
                    for k in vals
                )
            )
    raise AssertionError(f"unhandled field {rule.field}")  # pragma: no cover


def compile_rules(rules: Iterable[HardRule]) -> ColumnElement[bool]:
    clauses = [rule_clause(r) for r in rules]
    return and_(true(), *clauses) if clauses else true()


def active_hard_rules(memories: Sequence[Memory], at: datetime | None = None) -> list[HardRule]:
    """Confirmed, unexpired hard_rule memories whose value validates."""
    at = at or datetime.now(UTC)
    out: list[HardRule] = []
    for m in memories:
        if m.type != "hard_rule" or not m.confirmed:
            continue
        if m.expires_at is not None and m.expires_at <= at:
            continue
        rule = parse_rule(m.value)
        if rule is not None:
            out.append(rule)
    return out
