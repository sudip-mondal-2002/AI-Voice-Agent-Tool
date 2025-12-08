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
  agent_id: string;
  driver_name: string;
  load_id: string;
}

export interface RegisterCallResponse {
  access_token: string;
  call_id: string;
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
};
