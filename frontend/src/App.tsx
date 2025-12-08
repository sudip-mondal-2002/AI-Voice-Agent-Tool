import { useState } from 'react';
import { Toaster } from 'react-hot-toast';
import { AgentConfig } from './components/AgentConfig';
import { CallDashboard } from './components/CallDashboard';
import { CallHistory } from './components/CallHistory';

function App() {
  // Counter to trigger call history refresh when a call ends
  const [historyRefreshTrigger, setHistoryRefreshTrigger] = useState(0);

  const handleCallEnded = () => {
    // Increment trigger to refresh call history
    setHistoryRefreshTrigger(prev => prev + 1);
  };

  return (
    <div className="min-h-screen bg-gray-100">
      <Toaster position="top-right" />
      
      {/* Header */}
      <header className="bg-white shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-4 sm:px-6 lg:px-8">
          <h1 className="text-2xl font-bold text-gray-900">
            AI Voice Agent Dashboard
          </h1>
          <p className="text-sm text-gray-500">
            Configure, test, and review AI voice agent calls
          </p>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 py-8 sm:px-6 lg:px-8">
        <div className="grid lg:grid-cols-2 gap-6 mb-8">
          <AgentConfig />
          <CallDashboard onCallEnded={handleCallEnded} />
        </div>
        
        {/* Call History Section */}
        <CallHistory refreshTrigger={historyRefreshTrigger} />
      </main>
    </div>
  );
}

export default App
