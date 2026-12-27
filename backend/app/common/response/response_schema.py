from datetime import datetime
from typing import Any, Generic, TypeVar

from better_crud import AbstractResponseModel
from fastapi import Response
from pydantic import ConfigDict

from app.config.settings import settings

from .masking import mask_sensitive_data
from .response_code import CustomResponse, CustomResponseCode
from .serializers import BaseResponse

T = TypeVar("T")

__all__ = ["ResponseModel", "response_base"]


class ResponseModel(AbstractResponseModel, Generic[T]):
    model_config = ConfigDict(
        json_encoders={datetime: lambda x: x.strftime(settings.DATETIME_FORMAT)}
    )

    code: int = CustomResponseCode.HTTP_200.code
    msg: str = CustomResponseCode.HTTP_200.msg
    #: Stable translatable error identifier (P4-14); ``None`` on success.
    error_code: str | None = None
    data: T | None = None

    def __init__(self, **data: Any) -> None:
        # Mask sensitive fields centrally; both the BetterCRUD factory (via
        # ``create``) and hand-written endpoints (via ``response_base``) end
        # up constructing this model.
        if "data" in data:
            data["data"] = mask_sensitive_data(data["data"])
        super().__init__(**data)

    @classmethod
    def create(cls, content: Any):
        return cls(data=content, msg="success")


class ResponseBase:
    @staticmethod
    def __response(
        *,
        res: CustomResponseCode | CustomResponse = None,
        data: Any | None = None,
        error_code: str | None = None,
    ) -> ResponseModel:
        return ResponseModel(
            code=res.code, msg=res.msg, error_code=error_code, data=data
        )

    def success(
        self,
        *,
        res: CustomResponseCode | CustomResponse = CustomResponseCode.HTTP_200,
        data: Any | None = None,
    ) -> ResponseModel:
        return self.__response(res=res, data=data)

    def fail(
        self,
        *,
        res: CustomResponseCode | CustomResponse = CustomResponseCode.HTTP_400,
        data: Any = None,
        error_code: str | None = None,
    ) -> ResponseModel:
        return self.__response(res=res, data=data, error_code=error_code)

    @staticmethod
    def fast_success(
        *,
        res: CustomResponseCode | CustomResponse = CustomResponseCode.HTTP_200,
        data: Any | None = None,
    ) -> Response:
        return BaseResponse({"code": res.code, "msg": res.msg, "data": data})


response_base: ResponseBase = ResponseBase()
