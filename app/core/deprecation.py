from datetime import UTC, datetime
from email.utils import format_datetime

from fastapi import Depends, Response


def deprecated(since: datetime, sunset: datetime):
    """Use with deprecated=True:  @router.get(..., deprecated=True, dependencies=[deprecated(a, b)])"""
    def headers(response: Response) -> None:
        response.headers["Deprecation"] = f"@{int(since.timestamp())}"  # RFC 9745
        response.headers["Sunset"] = format_datetime(sunset.astimezone(UTC), usegmt=True)  # RFC 8594
    return Depends(headers)
