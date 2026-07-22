export type TaskStatus =
  | 'queued'
  | 'running'
  | 'paused'
  | 'waiting_for_input'
  | 'stopping'
  | 'completed'
  | 'failed'
  | 'cancelled'

export interface Message {
  role: 'user' | 'assistant' | 'system'
  content: string
  created_at: string
  step?: number
}

export interface Task {
  id: string
  task: string
  status: TaskStatus
  created_at: string
  updated_at: string
  messages: Message[]
  screenshot?: string
  result?: string
  error?: string
  history_url?: string
  gif_url?: string
}

export interface LlmSettings {
  provider: string
  model_name: string
  temperature: number
  use_vision: boolean
  base_url?: string
  api_key?: string
  ollama_num_ctx: number
}

export interface Settings {
  agent: {
    llm: LlmSettings
    planner: LlmSettings & { enabled: boolean }
    override_system_prompt?: string
    extend_system_prompt?: string
    max_steps: number
    max_actions: number
    max_input_tokens: number
    tool_calling_method?: string
    mcp_server_config?: Record<string, unknown>
  }
  browser: {
    use_own_browser: boolean
    headless: boolean
    disable_security: boolean
    browser_binary_path?: string
    browser_user_data_dir?: string
    cdp_url?: string
    wss_url?: string
    window_width: number
    window_height: number
    recording_path?: string
    trace_path?: string
    history_path: string
    download_path: string
  }
}
