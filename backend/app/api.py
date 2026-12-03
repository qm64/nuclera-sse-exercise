from collections.abc import Sequence
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Request, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, field_validator

from app.config import API_PREFIX
from app.repository import DuplicateNameError, Experiment, StoreFullError
from app.validation import (
    Analysis,
    Rule,
    RuleViolation,
    analyse_sequences,
    validate_name,
)

# --- Request models ---------------------------------------------------------


def _reject_unencodable(value: str) -> str:
    # A lone surrogate (JSON "\ud800") cannot become UTF-8. Stored or echoed, it
    # would make a later response fail with a 500.
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        raise ValueError("text must be valid Unicode (no unpaired surrogate)") from None
    return value


class ValidateRequest(BaseModel):
    sequences: list[str]

    @field_validator("sequences")
    @classmethod
    def _sequences_encodable(cls, values: list[str]) -> list[str]:
        for value in values:
            _reject_unencodable(value)
        return values


class CreateExperimentRequest(ValidateRequest):
    name: str

    @field_validator("name")
    @classmethod
    def _name_encodable(cls, value: str) -> str:
        return _reject_unencodable(value)


# --- Response models: they make the OpenAPI page show the JSON shapes -------


class RuleViolationModel(BaseModel):
    rule: Rule
    message: str
    sequence_numbers: list[int] | None = None
    details: dict[str, Any] | None = None


class SequenceAnalysisModel(BaseModel):
    number: int
    sequence: str
    middle_start: int
    middle_length: int


class AnalysisModel(BaseModel):
    valid: bool
    prefix: str
    postfix: str
    sequences: list[SequenceAnalysisModel]
    errors: list[RuleViolationModel]


class ExperimentSummaryModel(BaseModel):
    id: str
    name: str
    created_at: datetime
    sequence_count: int


class ExperimentDetailModel(ExperimentSummaryModel):
    sequences: list[str]
    analysis: AnalysisModel


class ErrorBodyModel(BaseModel):
    errors: list[RuleViolationModel]


def _error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    # Without this, the docs page shows FastAPI's default 422 body, not ours.
    return {code: {"model": ErrorBodyModel} for code in status_codes}


# --- Error bodies: error_response is the one place that builds them ---------


def violation_to_dict(violation: RuleViolation) -> dict[str, Any]:
    item: dict[str, Any] = {"rule": violation.rule.value, "message": violation.message}
    # Optional keys are left out, not set to null, so clients test for presence.
    if violation.sequence_numbers is not None:
        item["sequence_numbers"] = list(violation.sequence_numbers)
    if violation.details is not None:
        item["details"] = violation.details
    return item


def error_response(status_code: int, violations: Sequence[RuleViolation]) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={"errors": [violation_to_dict(v) for v in violations]},
    )


# --- Conversion from domain objects to response data ------------------------


def analysis_to_dict(analysis: Analysis) -> dict[str, Any]:
    return {
        "valid": analysis.valid,
        "prefix": analysis.prefix,
        "postfix": analysis.postfix,
        "sequences": [
            {
                "number": s.number,
                "sequence": s.sequence,
                "middle_start": s.middle_start,
                "middle_length": s.middle_length,
            }
            for s in analysis.sequences
        ],
        "errors": [violation_to_dict(v) for v in analysis.errors],
    }


def summary_to_dict(experiment: Experiment) -> dict[str, Any]:
    return {
        "id": experiment.id,
        "name": experiment.name,
        "created_at": experiment.created_at,
        "sequence_count": len(experiment.sequences),
    }


def detail_to_dict(experiment: Experiment) -> dict[str, Any]:
    return {
        **summary_to_dict(experiment),
        "sequences": list(experiment.sequences),
        "analysis": analysis_to_dict(experiment.analysis),
    }


def duplicate_name_violation(name: str, existing: Experiment) -> RuleViolation:
    return RuleViolation(
        Rule.DUPLICATE_NAME,
        f"Name '{name}' matches existing experiment {existing.id} '{existing.name}' "
        "(names are compared without case or surrounding spaces)",
        details={
            "existing": {
                "id": existing.id,
                "name": existing.name,
                "created_at": existing.created_at.isoformat(),
            }
        },
    )


def store_full_violation(limit: int) -> RuleViolation:
    return RuleViolation(
        Rule.STORE_FULL,
        f"The store holds the maximum of {limit} experiments; "
        "no more can be created until the app restarts",
    )


# --- Routes -----------------------------------------------------------------
# response_model_exclude_none keeps absent error fields absent (design 7.3).
# Each route returns data (FastAPI checks it against response_model) or, for
# a failure, the result of error_response.


def create_api_router() -> APIRouter:
    router = APIRouter(prefix=API_PREFIX)

    @router.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @router.post(
        "/validate",
        response_model=AnalysisModel,
        response_model_exclude_none=True,
        responses=_error_responses(413, 422),
    )
    async def validate(body: ValidateRequest, request: Request):
        # Nothing is stored: the live preview calls this on every pause in typing.
        analysis = analyse_sequences(body.sequences, request.app.state.alphabet)
        return analysis_to_dict(analysis)

    @router.post(
        "/experiments",
        status_code=status.HTTP_201_CREATED,
        response_model=ExperimentDetailModel,
        response_model_exclude_none=True,
        responses=_error_responses(409, 413, 422),
    )
    async def create_experiment(body: CreateExperimentRequest, request: Request):
        name, name_violations = validate_name(body.name)
        analysis = analyse_sequences(body.sequences, request.app.state.alphabet)

        # Content errors come first: the user fixes content before store state.
        content_violations = [*name_violations, *analysis.errors]
        if content_violations:
            return error_response(status.HTTP_422_UNPROCESSABLE_CONTENT, content_violations)

        # The analysis lists only non-empty sequences; all 20 are there when valid.
        normalised_sequences = [s.sequence for s in analysis.sequences]
        try:
            experiment = request.app.state.repository.add_if_name_unique(
                name, normalised_sequences, analysis
            )
        except DuplicateNameError as error:
            return error_response(
                status.HTTP_409_CONFLICT, [duplicate_name_violation(name, error.existing)]
            )
        except StoreFullError as error:
            return error_response(status.HTTP_409_CONFLICT, [store_full_violation(error.limit)])
        return detail_to_dict(experiment)

    @router.get("/experiments", response_model=list[ExperimentSummaryModel])
    async def list_experiments(request: Request):
        experiments = request.app.state.repository.list_newest_first()
        return [summary_to_dict(e) for e in experiments]

    @router.get(
        "/experiments/{experiment_id}",
        response_model=ExperimentDetailModel,
        response_model_exclude_none=True,
        responses=_error_responses(404, 422),
    )
    async def get_experiment(experiment_id: str, request: Request):
        experiment = request.app.state.repository.get(experiment_id)
        if experiment is None:
            return error_response(
                status.HTTP_404_NOT_FOUND,
                [RuleViolation(Rule.NOT_FOUND, f"No experiment with ID '{experiment_id}'")],
            )
        return detail_to_dict(experiment)

    return router
