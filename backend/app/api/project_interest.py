from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from ..database import transaction
from ..personal_projects import Interest, read_interest, save_interest
from ..studio_candidate_pool import prepare_interest
from .auth import MUTATION_ERRORS, UNAUTHORIZED, SessionToken, current_learner, mutation, require_token


router = APIRouter(prefix="/api/projects", responses={
    **UNAUTHORIZED, 503: {"description": "Database unavailable"},
})


class InterestPreference(BaseModel):
    model_config = ConfigDict(extra="forbid")
    interest: Interest


@router.get("/interest")
def get_interest(token: SessionToken) -> InterestPreference:
    digest = require_token(token)
    with transaction() as cursor:
        user = current_learner(cursor, digest)
        return InterestPreference(interest=read_interest(cursor, user.id))


@router.put("/interest", dependencies=mutation, responses=MUTATION_ERRORS)
def set_interest(body: InterestPreference, token: SessionToken) -> InterestPreference:
    digest = require_token(token)
    with transaction() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        user = current_learner(cursor, digest, lock=True)
        save_interest(cursor, user.id, body.interest)
        prepare_interest(cursor, user.id, body.interest)
    return body
