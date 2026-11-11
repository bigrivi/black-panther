from typing import Any

from fastapi.responses import JSONResponse


class BaseResponse(JSONResponse):

    def render(self, content: Any) -> bytes:
        return super().render(content)
