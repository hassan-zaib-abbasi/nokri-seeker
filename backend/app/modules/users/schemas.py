from pydantic import BaseModel, Field

from app.modules.users.public import UserView


class MeView(UserView):
    permissions: list[str]


class UpdateMeRequest(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
