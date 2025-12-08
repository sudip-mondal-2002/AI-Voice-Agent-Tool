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
};
