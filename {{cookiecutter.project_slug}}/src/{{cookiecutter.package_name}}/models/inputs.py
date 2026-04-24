from pydantic import BaseModel


class PipelineInput(BaseModel):
    product: str
    version: str
    workspace_dir: str = "."
