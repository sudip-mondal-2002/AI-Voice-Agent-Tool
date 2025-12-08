import { useState, useRef } from 'react';
import toast from 'react-hot-toast';
import { RetellWebClient } from 'retell-client-js-sdk';
import { api } from '../api/client';

// You need to set this to your Retell Agent ID
const RETELL_AGENT_ID = import.meta.env.VITE_RETELL_AGENT_ID || '';

type CallStatus = 'idle' | 'connecting' | 'connected' | 'ended' | 'error';

export function CallDashboard() {
  const [driverName, setDriverName] = useState('');
  const [loadId, setLoadId] = useState('');
  const [agentId, setAgentId] = useState(RETELL_AGENT_ID);
  const [callStatus, setCallStatus] = useState<CallStatus>('idle');
  const [currentCallId, setCurrentCallId] = useState<string | null>(null);
  
  const retellClientRef = useRef<RetellWebClient | null>(null);

  const handleStartCall = async () => {
    if (!driverName.trim()) {
      toast.error('Driver name is required');
      return;
    }
    if (!loadId.trim()) {
      toast.error('Load ID is required');
      return;
    }
    if (!agentId.trim()) {
      toast.error('Agent ID is required');
      return;
    }

    setCallStatus('connecting');
    
    try {
      // Register the call with our backend
      const { access_token, call_id } = await api.registerCall({
        agent_id: agentId,
        driver_name: driverName,
        load_id: loadId,
      });
      
      setCurrentCallId(call_id);
      console.log('[Call] Registered call:', call_id);
      
      // Initialize Retell Web Client
      const retellClient = new RetellWebClient();
      retellClientRef.current = retellClient;
      
      // Set up event handlers
      retellClient.on('call_started', () => {
        console.log('[Retell] Call started');
        setCallStatus('connected');
        toast.success('Call connected!');
      });
      
      retellClient.on('call_ended', () => {
        console.log('[Retell] Call ended');
        setCallStatus('ended');
        toast('Call ended', { icon: '📞' });
      });
      
      retellClient.on('error', (error) => {
        console.error('[Retell] Error:', error);
        setCallStatus('error');
        toast.error(`Call error: ${error.message || 'Unknown error'}`);
      });
      
      retellClient.on('update', (update) => {
        // Handle real-time updates (transcript, etc.)
        console.log('[Retell] Update:', update);
      });
      
      // Start the call with access token
      await retellClient.startCall({
        accessToken: access_token,
      });
      
    } catch (error) {
      console.error('[Call] Error starting call:', error);
      setCallStatus('error');
      toast.error(error instanceof Error ? error.message : 'Failed to start call');
    }
  };

  const handleEndCall = () => {
    if (retellClientRef.current) {
      retellClientRef.current.stopCall();
      retellClientRef.current = null;
    }
    setCallStatus('idle');
    setCurrentCallId(null);
  };

  const getStatusColor = () => {
    switch (callStatus) {
      case 'connecting': return 'text-yellow-600';
      case 'connected': return 'text-green-600';
      case 'ended': return 'text-gray-600';
      case 'error': return 'text-red-600';
      default: return 'text-gray-400';
    }
  };

  const getStatusText = () => {
    switch (callStatus) {
      case 'connecting': return 'Connecting...';
      case 'connected': return 'Connected';
      case 'ended': return 'Call Ended';
      case 'error': return 'Error';
      default: return 'Ready';
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-md p-6">
      <h2 className="text-2xl font-bold text-gray-800 mb-6">Call Dashboard</h2>
      
      <div className="space-y-4">
        {/* Agent ID */}
        <div>
          <label htmlFor="agentId" className="block text-sm font-medium text-gray-700 mb-1">
            Retell Agent ID
          </label>
          <input
            type="text"
            id="agentId"
            value={agentId}
            onChange={(e) => setAgentId(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            placeholder="agent_xxxxx"
            disabled={callStatus === 'connecting' || callStatus === 'connected'}
          />
        </div>

        {/* Driver Name */}
        <div>
          <label htmlFor="driverName" className="block text-sm font-medium text-gray-700 mb-1">
            Driver Name
          </label>
          <input
            type="text"
            id="driverName"
            value={driverName}
            onChange={(e) => setDriverName(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            placeholder="e.g., Mike Johnson"
            disabled={callStatus === 'connecting' || callStatus === 'connected'}
          />
        </div>

        {/* Load ID */}
        <div>
          <label htmlFor="loadId" className="block text-sm font-medium text-gray-700 mb-1">
            Load ID
          </label>
          <input
            type="text"
            id="loadId"
            value={loadId}
            onChange={(e) => setLoadId(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            placeholder="e.g., 7891-B"
            disabled={callStatus === 'connecting' || callStatus === 'connected'}
          />
        </div>

        {/* Call Status */}
        <div className="flex items-center justify-between py-4 border-t border-gray-200">
          <div className="flex items-center gap-2">
            <div className={`w-3 h-3 rounded-full ${
              callStatus === 'connected' ? 'bg-green-500 animate-pulse' :
              callStatus === 'connecting' ? 'bg-yellow-500 animate-pulse' :
              callStatus === 'error' ? 'bg-red-500' :
              'bg-gray-300'
            }`} />
            <span className={`font-medium ${getStatusColor()}`}>
              {getStatusText()}
            </span>
            {currentCallId && (
              <span className="text-xs text-gray-400 ml-2">
                ID: {currentCallId.slice(0, 12)}...
              </span>
            )}
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex gap-3">
          {callStatus === 'idle' || callStatus === 'ended' || callStatus === 'error' ? (
            <button
              onClick={handleStartCall}
              className="flex-1 px-6 py-3 bg-green-600 text-white font-medium rounded-md hover:bg-green-700 focus:outline-none focus:ring-2 focus:ring-green-500 focus:ring-offset-2 transition-colors"
            >
              🎤 Start Test Call
            </button>
          ) : (
            <button
              onClick={handleEndCall}
              disabled={callStatus === 'connecting'}
              className="flex-1 px-6 py-3 bg-red-600 text-white font-medium rounded-md hover:bg-red-700 focus:outline-none focus:ring-2 focus:ring-red-500 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
            >
              📞 End Call
            </button>
          )}
        </div>

        {/* Instructions */}
        <div className="mt-4 p-4 bg-blue-50 rounded-md">
          <h3 className="text-sm font-medium text-blue-800 mb-2">Instructions</h3>
          <ul className="text-sm text-blue-700 space-y-1">
            <li>• Enter your Retell Agent ID from the Retell dashboard</li>
            <li>• Fill in the driver name and load ID for the test call</li>
            <li>• Click "Start Test Call" to begin - allow microphone access</li>
            <li>• The system prompt will use {'{{driver_name}}'} and {'{{load_id}}'} placeholders</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
