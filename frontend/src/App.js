import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider } from './context/AuthContext';
import { SocketProvider } from './context/SocketContext';
import ProtectedRoute from './components/ProtectedRoute';

import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import ViolationsList from './pages/ViolationsList';
import ViolationDetail from './pages/ViolationDetail';
import AddViolation from './pages/AddViolation';
import UserManagement from './pages/UserManagement';
import CameraConfig from './pages/CameraConfig';
import Challans from './pages/Challans';
import Alerts from './pages/Alerts';
import VideoAnalysis from './pages/VideoAnalysis';

function App() {
  return (
    <AuthProvider>
      <SocketProvider>
        <Router>
          <Routes>
            <Route path="/login" element={<Login />} />

            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <Dashboard />
                </ProtectedRoute>
              }
            />

            <Route
              path="/violations"
              element={
                <ProtectedRoute>
                  <ViolationsList />
                </ProtectedRoute>
              }
            />

            <Route
              path="/violations/:id"
              element={
                <ProtectedRoute>
                  <ViolationDetail />
                </ProtectedRoute>
              }
            />

            <Route
              path="/violations/new"
              element={
                <ProtectedRoute allowedRoles={['ADMIN', 'OFFICER']}>
                  <AddViolation />
                </ProtectedRoute>
              }
            />

            <Route
              path="/users"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <UserManagement />
                </ProtectedRoute>
              }
            />

            {/* Phase-2 Routes */}
            <Route
              path="/cameras"
              element={
                <ProtectedRoute allowedRoles={['ADMIN']}>
                  <CameraConfig />
                </ProtectedRoute>
              }
            />

            <Route
              path="/challans"
              element={
                <ProtectedRoute>
                  <Challans />
                </ProtectedRoute>
              }
            />

            <Route
              path="/alerts"
              element={
                <ProtectedRoute>
                  <Alerts />
                </ProtectedRoute>
              }
            />

            <Route
              path="/video-analysis"
              element={
                <ProtectedRoute allowedRoles={['ADMIN', 'OFFICER']}>
                  <VideoAnalysis />
                </ProtectedRoute>
              }
            />

            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </Router>
      </SocketProvider>
    </AuthProvider>
  );
}

export default App;
