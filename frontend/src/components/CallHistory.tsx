import { useState, useEffect } from 'react';
import { api } from '../api/client';
import type { CallLog, StructuredAnalysis } from '../api/client';

// Helper to safely get string values from analysis (excludes action_items which is an array)
type StringKeys = Exclude<keyof StructuredAnalysis, 'action_items'>;
const getAnalysisValue = (analysis: StructuredAnalysis | null, key: StringKeys): string => {
  if (!analysis || !analysis[key]) return '';
  return analysis[key];
};

interface CallDetailModalProps {
  call: CallLog | null;
  onClose: () => void;
}

function CallDetailModal({ call, onClose }: CallDetailModalProps) {
  if (!call) return null;

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleString();
  };

  const getStatusColor = (status: string) => {
    switch (status.toUpperCase()) {
      case 'EMERGENCY': return 'bg-red-100 text-red-800';
      case 'COMPLETED': return 'bg-green-100 text-green-800';
      case 'PENDING': return 'bg-yellow-100 text-yellow-800';
      default: return 'bg-gray-100 text-gray-800';
    }
  };

  return (
    <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50 p-4">
      <div className="bg-white rounded-lg shadow-xl max-w-6xl w-full max-h-[90vh] overflow-hidden">
        {/* Header */}
        <div className="bg-gray-50 px-6 py-4 border-b flex items-center justify-between">
          <div>
            <h2 className="text-xl font-bold text-gray-800">Call Details</h2>
            <p className="text-sm text-gray-500">
              {call.driver_name} • Load {call.load_id} • {formatDate(call.created_at)}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(call.status)}`}>
              {call.status.toUpperCase()}
            </span>
            <button
              onClick={onClose}
              className="text-gray-500 hover:text-gray-700 text-2xl leading-none"
            >
              &times;
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="p-6 overflow-y-auto max-h-[calc(90vh-100px)]">
          <div className="grid lg:grid-cols-2 gap-6">
            {/* Structured Analysis */}
            <div>
              <h3 className="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
                <span>📊</span> Structured Analysis
              </h3>
              <div className="bg-gray-50 rounded-lg p-4 h-[400px] overflow-y-auto">
                {call.structured_analysis ? (
                  <div className="space-y-3">
                    {/* Summary */}
                    {getAnalysisValue(call.structured_analysis, 'summary') && (
                      <div className="bg-blue-50 p-3 rounded-lg">
                        <p className="text-sm font-medium text-blue-800">Summary</p>
                        <p className="text-blue-900">{getAnalysisValue(call.structured_analysis, 'summary')}</p>
                      </div>
                    )}
                    
                    {/* Key Fields */}
                    <div className="grid grid-cols-2 gap-3">
                      {getAnalysisValue(call.structured_analysis, 'call_outcome') && (
                        <div className="bg-white p-3 rounded border">
                          <p className="text-xs text-gray-500 uppercase">Call Outcome</p>
                          <p className="font-medium">{getAnalysisValue(call.structured_analysis, 'call_outcome').replace(/_/g, ' ')}</p>
                        </div>
                      )}
                      {getAnalysisValue(call.structured_analysis, 'driver_status') && (
                        <div className="bg-white p-3 rounded border">
                          <p className="text-xs text-gray-500 uppercase">Driver Status</p>
                          <p className="font-medium capitalize">{getAnalysisValue(call.structured_analysis, 'driver_status')}</p>
                        </div>
                      )}
                      {getAnalysisValue(call.structured_analysis, 'current_location') && (
                        <div className="bg-white p-3 rounded border">
                          <p className="text-xs text-gray-500 uppercase">Location</p>
                          <p className="font-medium">{getAnalysisValue(call.structured_analysis, 'current_location')}</p>
                        </div>
                      )}
                      {getAnalysisValue(call.structured_analysis, 'eta') && (
                        <div className="bg-white p-3 rounded border">
                          <p className="text-xs text-gray-500 uppercase">ETA</p>
                          <p className="font-medium">{getAnalysisValue(call.structured_analysis, 'eta')}</p>
                        </div>
                      )}
                      {getAnalysisValue(call.structured_analysis, 'door_number') && (
                        <div className="bg-white p-3 rounded border">
                          <p className="text-xs text-gray-500 uppercase">Door Number</p>
                          <p className="font-medium">{getAnalysisValue(call.structured_analysis, 'door_number')}</p>
                        </div>
                      )}
                      {getAnalysisValue(call.structured_analysis, 'driver_sentiment') && (
                        <div className="bg-white p-3 rounded border">
                          <p className="text-xs text-gray-500 uppercase">Driver Sentiment</p>
                          <p className="font-medium capitalize">{getAnalysisValue(call.structured_analysis, 'driver_sentiment')}</p>
                        </div>
                      )}
                    </div>

                    {/* Emergency Details */}
                    {call.structured_analysis.emergency_details && (
                      <div className="bg-red-50 p-3 rounded-lg border border-red-200">
                        <p className="text-sm font-medium text-red-800 mb-2">Emergency Details</p>
                        <pre className="text-xs text-red-900 overflow-x-auto">
                          {JSON.stringify(call.structured_analysis.emergency_details, null, 2)}
                        </pre>
                      </div>
                    )}

                    {/* Action Items */}
                    {Array.isArray(call.structured_analysis.action_items) && call.structured_analysis.action_items.length > 0 && (
                      <div className="bg-yellow-50 p-3 rounded-lg">
                        <p className="text-sm font-medium text-yellow-800 mb-2">Action Items</p>
                        <ul className="list-disc list-inside text-sm text-yellow-900">
                          {(call.structured_analysis.action_items as string[]).map((item, i) => (
                            <li key={i}>{item}</li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Full JSON */}
                    <details className="mt-4">
                      <summary className="cursor-pointer text-sm text-gray-500 hover:text-gray-700">
                        View Raw JSON
                      </summary>
                      <pre className="mt-2 bg-gray-100 p-3 rounded text-xs overflow-x-auto">
                        {JSON.stringify(call.structured_analysis, null, 2)}
                      </pre>
                    </details>
                  </div>
                ) : (
                  <p className="text-gray-500 text-center py-10">No analysis available</p>
                )}
              </div>
            </div>

            {/* Transcript */}
            <div>
              <h3 className="text-lg font-semibold text-gray-800 mb-3 flex items-center gap-2">
                <span>📝</span> Full Transcript
              </h3>
              <div className="bg-gray-50 rounded-lg p-4 h-[400px] overflow-y-auto">
                {call.transcript ? (
                  <div className="space-y-2 font-mono text-sm">
                    {call.transcript.split('\n').map((line, i) => {
                      const isAgent = line.toLowerCase().startsWith('agent:');
                      const isUser = line.toLowerCase().startsWith('user:');
                      return (
                        <p
                          key={i}
                          className={`p-2 rounded ${
                            isAgent ? 'bg-blue-100 text-blue-900' :
                            isUser ? 'bg-green-100 text-green-900' :
                            'text-gray-700'
                          }`}
                        >
                          {line}
                        </p>
                      );
                    })}
                  </div>
                ) : (
                  <p className="text-gray-500 text-center py-10">No transcript available</p>
                )}
              </div>
            </div>
          </div>

          {/* Metadata */}
          <div className="mt-6 pt-4 border-t">
            <div className="grid grid-cols-4 gap-4 text-sm">
              <div>
                <p className="text-gray-500">Call ID</p>
                <p className="font-mono text-xs">{call.retell_call_id || call.id}</p>
              </div>
              <div>
                <p className="text-gray-500">Phone</p>
                <p>{call.phone_number}</p>
              </div>
              <div>
                <p className="text-gray-500">Created</p>
                <p>{formatDate(call.created_at)}</p>
              </div>
              <div>
                <p className="text-gray-500">Updated</p>
                <p>{formatDate(call.updated_at)}</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

interface CallHistoryProps {
  refreshTrigger?: number;  // Increment to trigger refresh
}

export function CallHistory({ refreshTrigger }: CallHistoryProps) {
  const [calls, setCalls] = useState<CallLog[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [selectedCall, setSelectedCall] = useState<CallLog | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [error, setError] = useState<string | null>(null);

  const loadCalls = async () => {
    setIsLoading(true);
    setError(null);
    try {
      const data = await api.getCallHistory(50, statusFilter || undefined);
      setCalls(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load calls');
      console.error('Failed to load calls:', err);
    } finally {
      setIsLoading(false);
    }
  };

  // Refresh when filter changes or when refreshTrigger changes
  useEffect(() => {
    loadCalls();
  }, [statusFilter, refreshTrigger]);

  const formatDate = (dateStr: string) => {
    return new Date(dateStr).toLocaleString();
  };

  const getStatusBadge = (status: string) => {
    const colors: Record<string, string> = {
      'EMERGENCY': 'bg-red-100 text-red-800',
      'completed': 'bg-green-100 text-green-800',
      'pending': 'bg-yellow-100 text-yellow-800',
    };
    return colors[status] || 'bg-gray-100 text-gray-800';
  };

  const getOutcomeIcon = (analysis: StructuredAnalysis | null): string => {
    if (!analysis) return '❓';
    const outcome = analysis.call_outcome;
    if (!outcome) return '❓';
    
    switch (outcome) {
      case 'successful_checkin': return '✅';
      case 'arrival_confirmation': return '🎯';
      case 'delay_reported': return '⏰';
      case 'emergency_escalation': return '🚨';
      case 'status_update': return '📍';
      default: return '📞';
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-md">
      {/* Header */}
      <div className="px-6 py-4 border-b flex items-center justify-between">
        <h2 className="text-2xl font-bold text-gray-800">Call History</h2>
        <div className="flex items-center gap-3">
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-2 border border-gray-300 rounded-md text-sm"
          >
            <option value="">All Statuses</option>
            <option value="completed">Completed</option>
            <option value="EMERGENCY">Emergency</option>
            <option value="pending">Pending</option>
          </select>
          <button
            onClick={loadCalls}
            className="px-4 py-2 bg-blue-600 text-white rounded-md hover:bg-blue-700 text-sm"
          >
            Refresh
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto">
        {isLoading ? (
          <div className="p-10 text-center text-gray-500">Loading calls...</div>
        ) : error ? (
          <div className="p-10 text-center text-red-500">{error}</div>
        ) : calls.length === 0 ? (
          <div className="p-10 text-center text-gray-500">No calls found</div>
        ) : (
          <table className="w-full">
            <thead className="bg-gray-50">
              <tr>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Status
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Driver
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Load ID
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Outcome
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Date
                </th>
                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                  Actions
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {calls.map((call) => (
                <tr
                  key={call.id}
                  className="hover:bg-gray-50 cursor-pointer"
                  onClick={() => setSelectedCall(call)}
                >
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className={`px-2 py-1 text-xs font-medium rounded-full ${getStatusBadge(call.status)}`}>
                      {call.status.toUpperCase()}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <div className="font-medium text-gray-900">{call.driver_name}</div>
                    <div className="text-sm text-gray-500">{call.phone_number}</div>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-gray-700">
                    {call.load_id}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <span className="text-xl mr-2">{getOutcomeIcon(call.structured_analysis)}</span>
                    <span className="text-sm text-gray-600 capitalize">
                      {call.structured_analysis?.call_outcome 
                        ? String(call.structured_analysis.call_outcome).replace(/_/g, ' ')
                        : 'Pending analysis'}
                    </span>
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                    {formatDate(call.created_at)}
                  </td>
                  <td className="px-6 py-4 whitespace-nowrap">
                    <button
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedCall(call);
                      }}
                      className="text-blue-600 hover:text-blue-900 text-sm font-medium"
                    >
                      View Details
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {/* Modal */}
      {selectedCall && (
        <CallDetailModal
          call={selectedCall}
          onClose={() => setSelectedCall(null)}
        />
      )}
    </div>
  );
}
