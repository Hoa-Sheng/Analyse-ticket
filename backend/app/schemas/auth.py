from pydantic import BaseModel, ConfigDict, Field


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    login: str = Field(max_length=100)
    password: str = Field(max_length=200)


class Account(BaseModel):
    login: str
