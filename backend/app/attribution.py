"""Public provenance of an immutable learning resource."""

from pydantic import BaseModel


class Attribution(BaseModel):
    provider: str
    title: str
    url: str
    revision: str
    license: str
    licenseUrl: str
    noticeUrl: str
    changes: str
