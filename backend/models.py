from pydantic import BaseModel
from typing import Optional


class Workspace(BaseModel):
    id: str
    name: str
    mode: str
    description: str
    settings: str
    video_style: str = "telop"
    bgm_mode: str = "none"
    tts_engine: str = "auto"
    sub_mode: str = ""
    output_dir: str = ""
    created_at: str
    updated_at: str
    thumbnail: Optional[str] = None
    has_running_task: bool = False


class CreateWorkspaceRequest(BaseModel):
    name: str
    mode: str = "short"
    description: str = ""
    settings: str = ""
    video_style: str = "telop"
    bgm_mode: str = "none"
    tts_engine: str = "auto"
    sub_mode: str = ""
    output_dir: str = ""  # For "edit" mode: "basic", "h2s" (horizontal→short)


class UpdateWorkspaceConfig(BaseModel):
    settings: str = ""
    video_style: str = "telop"
    bgm_mode: str = "none"
    tts_engine: str = "auto"


class WorkspaceLog(BaseModel):
    id: int
    workspace_id: str
    level: str
    agent: str
    message: str
    created_at: str


class ResourceStatus(BaseModel):
    cpu_percent: float
    gpu_percent: float
    memory_percent: float
    memory_used_gb: float
    memory_total_gb: float
    electricity_cost_yen: float


class VideoFile(BaseModel):
    id: int
    workspace_id: str
    filename: str
    path: str
    size_bytes: int
    created_at: str


class SendCommandRequest(BaseModel):
    command: str
