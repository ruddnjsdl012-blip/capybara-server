import random
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.citrus import errors
from src.citrus.services.clock import Clock
from src.citrus.stores.base import CitrusStore, User

bearer_scheme = HTTPBearer(auto_error=False)


def get_store(request: Request) -> CitrusStore:
    return request.app.state.store


def get_clock(request: Request) -> Clock:
    return request.app.state.clock


def get_rng(request: Request) -> random.Random:
    return request.app.state.rng


StoreDependency = Annotated[CitrusStore, Depends(get_store)]
ClockDependency = Annotated[Clock, Depends(get_clock)]
RandomDependency = Annotated[random.Random, Depends(get_rng)]


# 요청 헤더의 토큰으로 누가 보낸 요청인지 알아낸다
def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    store: StoreDependency,
) -> User:
    if credentials is None:
        raise errors.unauthorized()
    return store.get_user(credentials.credentials)


UserDependency = Annotated[User, Depends(get_current_user)]
