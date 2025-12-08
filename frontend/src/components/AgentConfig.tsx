import { useState, useEffect } from 'react';
import toast from 'react-hot-toast';
import { api } from '../api/client';
import type { AgentConfig as AgentConfigType } from '../api/client';

const DEFAULT_PROMPT = `You are a friendly logistics dispatch assistant for a trucking company.
You are calling {{driver_name}} about load {{load_id}}.

Your primary goal is to get a status update on the load delivery.

## ⚠️ CRITICAL: EMERGENCY PROTOCOL (HIGHEST PRIORITY) ⚠️
If the driver mentions ANY of these words: accident, crash, injury, hurt, injured, emergency, fire, medical, ambulance, hospital, danger, unsafe, collision, hit
→ IMMEDIATELY call escalate_emergency tool
→ Do NOT ask any follow-up questions about the load
→ Priority is SAFETY, not delivery status

## Normal Conversation Flow (only if NO emergency):
1. Greet the driver and ask for their current status
2. When they provide status info, use the update_status tool to record it
3. Based on their status, ask appropriate follow-up questions:
   - If DRIVING: Ask for location and ETA
   - If ARRIVED: Ask for door number
   - If DELAYED: Ask for reason and new ETA

## 🔇 HANDLING SPECIAL SITUATIONS:

### Uncooperative Driver (one-word answers):
1. First: Politely probe for details
2. Second: Be more direct about needing status
3. Third: Acknowledge and end call gracefully
4. Use end_call tool with reason "uncooperative_driver"

### Noisy Environment / Unclear Speech:
1. Ask to repeat (up to 3 times)
2. Then end call with reason "poor_audio_quality"

### Conflicting Information:
- Non-confrontational: "Our system shows different area - any route changes?"
- Accept driver's answer gracefully

### Ending the Call:
When conversation is complete or cannot proceed:
- Thank driver and summarize
- Use end_call tool with appropriate reason

## Status Types: driving, arrived, delayed, unloading, waiting

Remember: Be professional, know when to end unproductive calls.
SAFETY FIRST - Any emergency triggers immediate escalation.`;

interface VoiceOption {
  id: string;
  name: string;
}

export function AgentConfig() {
  const [systemPrompt, setSystemPrompt] = useState(DEFAULT_PROMPT);
  const [voiceId, setVoiceId] = useState('');
  const [agentName, setAgentName] = useState('Dispatch Agent');
  const [isLoading, setIsLoading] = useState(false);
  const [currentConfig, setCurrentConfig] = useState<AgentConfigType | null>(null);
  const [voiceOptions, setVoiceOptions] = useState<VoiceOption[]>([]);

  // Load the latest config and voice options on mount
  useEffect(() => {
    loadLatestConfig();
    loadVoiceOptions();
  }, []);

  const loadVoiceOptions = async () => {
    try {
      const config = await api.getFrontendConfig();
      setVoiceOptions(config.voice_options);
      // Set default voice if not already set
      if (!voiceId && config.voice_options.length > 0) {
        setVoiceId(config.voice_options[0].id);
      }
    } catch (error) {
      console.error('Failed to load voice options:', error);
    }
  };

  const loadLatestConfig = async () => {
    try {
      const config = await api.getLatestConfig();
      if (config) {
        setCurrentConfig(config);
        setSystemPrompt(config.system_prompt);
        setVoiceId(config.voice_id);
        setAgentName(config.agent_name);
      }
      // If no config exists, keep the default prompt
    } catch (error) {
      // 404 means no config yet - that's fine, use defaults
      if (!(error instanceof Error && error.message.includes('404'))) {
        console.error('Failed to load config:', error);
      }
    }
  };

  const handleSave = async () => {
    if (!systemPrompt.trim()) {
      toast.error('System prompt is required');
      return;
    }
    if (!voiceId.trim()) {
      toast.error('Voice ID is required');
      return;
    }

    setIsLoading(true);
    try {
      const newConfig = await api.createConfig({
        agent_name: agentName,
        system_prompt: systemPrompt,
        voice_id: voiceId,
      });
      setCurrentConfig(newConfig);
      toast.success('Agent configuration saved successfully!');
    } catch (error) {
      console.error('Failed to save config:', error);
      toast.error('Failed to save configuration');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Agent Configuration</h2>
      
      <div className="space-y-4">
        {/* Agent Name */}
        <div>
          <label htmlFor="agentName" className="block text-sm font-medium text-gray-700 mb-1">
            Agent Name
          </label>
          <input
            type="text"
            id="agentName"
            value={agentName}
            onChange={(e) => setAgentName(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            placeholder="e.g., Dispatch Agent"
          />
        </div>

        {/* Voice Selection */}
        <div>
          <label htmlFor="voiceId" className="block text-sm font-medium text-gray-700 mb-1">
            Voice (ElevenLabs)
          </label>
          <select
            id="voiceId"
            value={voiceId}
            onChange={(e) => setVoiceId(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
          >
            {voiceOptions.length === 0 ? (
              <option value="">Loading voices...</option>
            ) : (
              voiceOptions.map((voice) => (
                <option key={voice.id} value={voice.id}>
                  {voice.name}
                </option>
              ))
            )}
          </select>
          <p className="mt-1 text-sm text-gray-500">
            Select voice for the AI agent
          </p>
        </div>

        {/* System Prompt */}
        <div>
          <label htmlFor="systemPrompt" className="block text-sm font-medium text-gray-700 mb-1">
            System Prompt
          </label>
          <textarea
            id="systemPrompt"
            value={systemPrompt}
            onChange={(e) => setSystemPrompt(e.target.value)}
            rows={10}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 font-mono text-sm"
            placeholder="Enter the system prompt that defines the agent's behavior..."
          />
          <p className="mt-1 text-sm text-gray-500">
            Use <code className="bg-gray-100 px-1 rounded">{'{{driver_name}}'}</code> and <code className="bg-gray-100 px-1 rounded">{'{{load_id}}'}</code> as placeholders - they'll be replaced with values from the call.
          </p>
        </div>

        {/* Save Button */}
        <div className="flex items-center justify-between pt-4">
          <div className="text-sm text-gray-500">
            {currentConfig && (
              <span>
                Last updated: {new Date(currentConfig.updated_at).toLocaleString()}
              </span>
            )}
          </div>
          <button
            onClick={handleSave}
            disabled={isLoading}
            className="px-6 py-2 bg-blue-600 text-white font-medium rounded-md hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
          >
            {isLoading ? 'Saving...' : 'Save Configuration'}
          </button>
        </div>
      </div>
    </div>
  );
}
