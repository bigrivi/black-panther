from pydantic import BaseModel


class CaptchaResponseModel(BaseModel):
    image_type: str
    image: str
    uuid: str
