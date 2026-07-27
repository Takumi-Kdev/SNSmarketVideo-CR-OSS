export type WorkspaceMode = 'short' | 'horizontal' | 'edit'

export interface Workspace {
  id: string
  name: string
  mode: string
  description: string
  settings: string
  video_style: string
  bgm_mode: string
  tts_engine: string
  sub_mode: string
  output_dir: string
  created_at: string
  updated_at: string
  thumbnail: string | null
  has_running_task: boolean
}

export interface WorkspaceLog {
  id: number
  workspace_id: string
  level: string
  agent: string
  message: string
  created_at: string
}

export interface ResourceStatus {
  cpu_percent: number
  gpu_percent: number
  memory_percent: number
  memory_used_gb: number
  memory_total_gb: number
  electricity_cost_yen: number
}

export interface VideoFile {
  id: number
  workspace_id: string
  filename: string
  path: string
  size_bytes: number
  created_at: string
}
