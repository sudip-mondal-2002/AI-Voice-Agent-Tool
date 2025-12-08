const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';

export interface AgentConfig {
  id: string;
  agent_name: string;
  system_prompt: string;
  voice_id: string;
  created_at: string;
  updated_at: string;
}

export interface AgentConfigCreate {
  agent_name?: string;
  system_prompt: string;
  voice_id: string;
}

export interface RegisterCallRequest {
  agent_id?: string;  // Optional - uses backend default if not provided
  driver_name: string;
  load_id: string;
  expected_location?: string;  // Expected GPS/system location for comparison
}

export interface VoiceOption {
  id: string;
  name: string;
}

export interface FrontendConfig {
  agent_id: string;
  voice_options: VoiceOption[];
}

export interface RegisterCallResponse {
  access_token: string;
  call_id: string;
}

export interface StructuredAnalysis {
  call_outcome: string;
  driver_status: string;
  current_location: string;
  eta: string;
  delay_reason: string;
  unloading_status: string;
  summary: string;
  door_number: string;
  driver_sentiment: string;
  emergency_details: string;
  action_items: string[];
}

export interface CallLog {
  id: string;
  driver_name: string;
  phone_number: string;
  load_id: string;
  transcript: string | null;
  structured_analysis: StructuredAnalysis | null;
  status: string;
  retell_call_id: string | null;
  created_at: string;
  updated_at: string;
}

export const api = {
  async createConfig(config: AgentConfigCreate): Promise<AgentConfig> {
    const response = await fetch(`${API_BASE_URL}/api/config/`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(config),
    });
    
    if (!response.ok) {
      throw new Error(`Failed to create config: ${response.statusText}`);
    }
    
    return response.json();
  },

  async getLatestConfig(): Promise<AgentConfig | null> {
    const response = await fetch(`${API_BASE_URL}/api/config/latest`);
    
    if (response.status === 404) {
      return null;
    }
    
    if (!response.ok) {
      throw new Error(`Failed to fetch config: ${response.statusText}`);
    }
    
    return response.json();
  },

  async getAllConfigs(): Promise<AgentConfig[]> {
    const response = await fetch(`${API_BASE_URL}/api/config/`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch configs: ${response.statusText}`);
    }
    
    return response.json();
  },

  async getFrontendConfig(): Promise<FrontendConfig> {
    const response = await fetch(`${API_BASE_URL}/api/calls/config`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch config: ${response.statusText}`);
    }
    
    return response.json();
  },

  async registerCall(request: RegisterCallRequest): Promise<RegisterCallResponse> {
    const response = await fetch(`${API_BASE_URL}/api/calls/register-call`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    });
    
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: response.statusText }));
      throw new Error(error.detail || 'Failed to register call');
    }
    
    return response.json();
  },

  async getCallHistory(limit: number = 50, status?: string): Promise<CallLog[]> {
    const params = new URLSearchParams({ limit: limit.toString() });
    if (status) params.append('status', status);
    
    const response = await fetch(`${API_BASE_URL}/api/calls/history?${params}`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch call history: ${response.statusText}`);
    }
    
    return response.json();
  },

  async getCallDetail(callId: string): Promise<CallLog> {
    const response = await fetch(`${API_BASE_URL}/api/calls/history/${callId}`);
    
    if (!response.ok) {
      throw new Error(`Failed to fetch call detail: ${response.statusText}`);
    }
    
    return response.json();
  },
};
