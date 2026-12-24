"""Additional HTTP validation for the local evaluator. Shared contracts stay intact."""
from math import isfinite

from pydantic import ConfigDict, Field, model_validator

from app import contracts

TEXT = "service"
FLAG = "feature_flags.batch_retries"


def valid_value(field: str, value: object) -> bool:
    if field == TEXT:
        return isinstance(value, str) and bool(value.strip())
    if field == FLAG:
        return type(value) is bool
    return type(value) is int or (type(value) is float and isfinite(value))


class RuleCondition(contracts.RuleCondition):
    model_config = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def check_operand(self):
        if self.operator in {"exists", "not_exists"}:
            return self
        if self.field in {TEXT, FLAG} and self.operator not in {"eq", "neq"}:
            raise ValueError("Only numeric fields support ordered comparisons")
        if not valid_value(self.field, self.value):
            raise ValueError(f"Invalid comparison value for {self.field}")
        return self


class RuleExpression(contracts.RuleExpression):
    model_config = ConfigDict(extra="forbid")
    all: list[RuleCondition] = Field(min_length=1, max_length=10)


class PreventiveRule(contracts.PreventiveRule):
    model_config = ConfigDict(extra="forbid")
    expression: RuleExpression


class ResolutionRequest(contracts.ResolutionRequest):
    proposed_rule: RuleExpression | None = None
