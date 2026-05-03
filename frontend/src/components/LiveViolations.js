import React, { useState, useEffect } from 'react';
import { useSocket } from '../context/SocketContext';
import { useNavigate } from 'react-router-dom';

const LiveViolations = ({ maxItems = 5 }) => {
  const [violations, setViolations] = useState([]);
  const { socket, connected, subscribe } = useSocket();
  const navigate = useNavigate();

  useEffect(() => {
    if (socket) {
      const unsubscribe = subscribe('violation:new', (violation) => {
        setViolations(prev => [violation, ...prev].slice(0, maxItems));
      });

      return unsubscribe;
    }
  }, [socket, subscribe, maxItems]);

  const getViolationColor = (type) => {
    const colors = {
      HELMET: 'bg-red-100 text-red-800 border-red-200',
      TRIPLE_RIDE: 'bg-orange-100 text-orange-800 border-orange-200',
      RED_LIGHT: 'bg-purple-100 text-purple-800 border-purple-200',
      OVERSPEED: 'bg-yellow-100 text-yellow-800 border-yellow-200',
      SPEEDING: 'bg-yellow-100 text-yellow-800 border-yellow-200',
      WRONG_LANE: 'bg-blue-100 text-blue-800 border-blue-200',
    };
    return colors[type] || 'bg-gray-100 text-gray-800 border-gray-200';
  };

  const formatTime = (timestamp) => {
    return new Date(timestamp).toLocaleTimeString('en-US', {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    });
  };

  return (
    <div className="card p-6">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xl font-bold text-secondary-900">Live Violations</h2>
        <div className="flex items-center">
          <span
            className={`h-3 w-3 rounded-full mr-2 ${
              connected ? 'bg-green-500 animate-pulse' : 'bg-red-500'
            }`}
          ></span>
          <span className="text-sm text-secondary-600">
            {connected ? 'Live' : 'Disconnected'}
          </span>
        </div>
      </div>

      {violations.length === 0 ? (
        <div className="text-center py-8 text-secondary-500">
          <svg
            className="w-12 h-12 mx-auto mb-3 text-secondary-300"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9"
            />
          </svg>
          <p className="font-medium">No new violations detected</p>
          <p className="text-sm mt-1">Real-time violations will appear here</p>
        </div>
      ) : (
        <div className="space-y-3">
          {violations.map((v, idx) => (
            <div
              key={v._id || idx}
              className="p-3 border rounded-lg hover:bg-gray-50 cursor-pointer transition-all duration-200 animate-fade-in"
              onClick={() => v._id && navigate(`/violations/${v._id}`)}
            >
              <div className="flex justify-between items-start">
                <div>
                  <span
                    className={`inline-block px-2 py-1 rounded text-xs font-medium border ${getViolationColor(
                      v.violationType
                    )}`}
                  >
                    {v.violationType?.replace('_', ' ')}
                  </span>
                  <p className="font-medium mt-1 text-secondary-900">
                    {v.licensePlate || 'Unknown Plate'}
                  </p>
                  <p className="text-sm text-secondary-500">{v.cameraId}</p>
                </div>
                <div className="text-right">
                  <p className="text-xs text-secondary-400">
                    {formatTime(v.timestamp)}
                  </p>
                  {v.confidence && (
                    <p className="text-xs text-secondary-500 mt-1">
                      {(v.confidence * 100).toFixed(0)}% confidence
                    </p>
                  )}
                  {v.source === 'AI' && (
                    <span className="inline-block mt-1 px-1.5 py-0.5 bg-primary-100 text-primary-700 text-xs rounded">
                      AI
                    </span>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default LiveViolations;
