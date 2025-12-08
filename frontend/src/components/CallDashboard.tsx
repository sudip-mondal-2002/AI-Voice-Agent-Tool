import { useState, useRef, useEffect } from 'react';
import toast from 'react-hot-toast';
import { RetellWebClient } from 'retell-client-js-sdk';
import { api } from '../api/client';

type CallStatus = 'idle' | 'connecting' | 'connected' | 'ended' | 'error';

interface CallDashboardProps {
  onCallEnded?: () => void;  // Callback when call ends for refreshing history
}

export function CallDashboard({ onCallEnded }: CallDashboardProps) {
  const [driverName, setDriverName] = useState('');
  const [loadId, setLoadId] = useState('');
  const [expectedLocation, setExpectedLocation] = useState('');
  const [agentId, setAgentId] = useState('');
  const [defaultAgentId, setDefaultAgentId] = useState('');
  const [callStatus, setCallStatus] = useState<CallStatus>('idle');
  const [currentCallId, setCurrentCallId] = useState<string | null>(null);
  const [showAgentOverride, setShowAgentOverride] = useState(false);
  
  const retellClientRef = useRef<RetellWebClient | null>(null);

  // Load config on mount
  useEffect(() => {
    const loadConfig = async () => {
      try {
        const config = await api.getFrontendConfig();
        setDefaultAgentId(config.agent_id);
        if (!agentId) {
          setAgentId(config.agent_id);
        }
      } catch (error) {
        console.error('Failed to load config:', error);
      }
    };
    loadConfig();
  }, []);

  const handleStartCall = async () => {
    if (!driverName.trim()) {
      toast.error('Driver name is required');
      return;
    }
    if (!loadId.trim()) {
      toast.error('Load ID is required');
      return;
    }

    setCallStatus('connecting');
    
    try {
      // Register the call with our backend
      const { access_token, call_id } = await api.registerCall({
        agent_id: showAgentOverride ? agentId : undefined,  // Use backend default if not overriding
        driver_name: driverName,
        load_id: loadId,
        expected_location: expectedLocation || undefined,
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
        // Trigger callback to refresh call history
        if (onCallEnded) {
          setTimeout(() => onCallEnded(), 1500);  // Small delay to let backend process
        }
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
        {/* Driver Name */}
        <div>
          <label htmlFor="driverName" className="block text-sm font-medium text-gray-700 mb-1">
            Driver Name *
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
            Load ID *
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

        {/* Expected Location */}
        <div>
          <label htmlFor="expectedLocation" className="block text-sm font-medium text-gray-700 mb-1">
            Expected Location (GPS/System)
          </label>
          <input
            type="text"
            id="expectedLocation"
            value={expectedLocation}
            onChange={(e) => setExpectedLocation(e.target.value)}
            className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
            placeholder="e.g., I-10 near Phoenix, AZ"
            disabled={callStatus === 'connecting' || callStatus === 'connected'}
          />
          <p className="mt-1 text-xs text-gray-500">
            Agent will compare driver's stated location against this
          </p>
        </div>

        {/* Agent ID Override */}
        <div className="border-t pt-4">
          <div className="flex items-center gap-2 mb-2">
            <input
              type="checkbox"
              id="showAgentOverride"
              checked={showAgentOverride}
              onChange={(e) => setShowAgentOverride(e.target.checked)}
              className="rounded text-blue-600"
              disabled={callStatus === 'connecting' || callStatus === 'connected'}
            />
            <label htmlFor="showAgentOverride" className="text-sm text-gray-600">
              Override Agent ID {defaultAgentId && `(default: ${defaultAgentId.slice(0, 15)}...)`}
            </label>
          </div>
          {showAgentOverride && (
            <input
              type="text"
              value={agentId}
              onChange={(e) => setAgentId(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500"
              placeholder="agent_xxxxx"
              disabled={callStatus === 'connecting' || callStatus === 'connected'}
            />
          )}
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
            <li>• Enter driver name and load ID (required)</li>
            <li>• Optionally enter expected location for GPS comparison</li>
            <li>• Click "Start Test Call" - allow microphone access</li>
            <li>• Say things like "I'm driving", "I've arrived", or report an emergency</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
