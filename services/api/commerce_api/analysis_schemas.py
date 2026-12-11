from pydantic import BaseModel, ConfigDict, Field, StrictInt


class AnalysisRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    expected_revision: StrictInt = Field(ge=1)


class ApplySilenceRequest(AnalysisRequest):
    indices: list[StrictInt] = Field(min_length=1, max_length=100)
