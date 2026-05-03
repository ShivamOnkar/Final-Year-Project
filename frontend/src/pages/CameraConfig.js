import React, { useState, useEffect } from 'react';
import axiosClient from '../api/axiosClient';
import MainLayout from '../components/Layout/MainLayout';
import { useAuth } from '../context/AuthContext';

const CameraConfig = () => {
  const [cameras, setCameras] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showModal, setShowModal] = useState(false);
  const [editingCamera, setEditingCamera] = useState(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const { hasRole } = useAuth();

  const [form, setForm] = useState({
    cameraId: '',
    location: '',
    description: '',
    sourceType: 'MP4',
    sourcePath: '',
    speedLimitKmph: 50,
    signalMode: 'MANUAL',
  });

  useEffect(() => {
    fetchCameras();
  }, []);

  const fetchCameras = async () => {
    try {
      const response = await axiosClient.get('/cameras');
      setCameras(response.data.cameras);
    } catch (error) {
      console.error('Error fetching cameras:', error);
      setError('Failed to load cameras');
    } finally {
      setLoading(false);
    }
  };

  const handleInputChange = (e) => {
    const { name, value } = e.target;
    setForm((prev) => ({ ...prev, [name]: value }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    try {
      if (editingCamera) {
        await axiosClient.patch(`/cameras/${editingCamera.cameraId}`, form);
        setSuccess('Camera updated successfully');
      } else {
        await axiosClient.post('/cameras', form);
        setSuccess('Camera created successfully');
      }
      setShowModal(false);
      setEditingCamera(null);
      resetForm();
      fetchCameras();
    } catch (error) {
      setError(error.response?.data?.message || 'Failed to save camera');
    }
  };

  const handleEdit = (camera) => {
    setEditingCamera(camera);
    setForm({
      cameraId: camera.cameraId,
      location: camera.location,
      description: camera.description || '',
      sourceType: camera.sourceType || 'MP4',
      sourcePath: camera.sourcePath || '',
      speedLimitKmph: camera.speedLimitKmph || 50,
      signalMode: camera.signalMode || 'MANUAL',
    });
    setShowModal(true);
  };

  const handleSignalToggle = async (cameraId, currentState) => {
    const newState = currentState === 'RED' ? 'GREEN' : 'RED';
    try {
      await axiosClient.patch(`/cameras/${cameraId}/signal`, { signalState: newState });
      fetchCameras();
    } catch (error) {
      setError('Failed to update signal state');
    }
  };

  const handleDelete = async (cameraId) => {
    if (window.confirm('Are you sure you want to delete this camera?')) {
      try {
        await axiosClient.delete(`/cameras/${cameraId}`);
        setSuccess('Camera deleted successfully');
        fetchCameras();
      } catch (error) {
        setError('Failed to delete camera');
      }
    }
  };

  const resetForm = () => {
    setForm({
      cameraId: '',
      location: '',
      description: '',
      sourceType: 'MP4',
      sourcePath: '',
      speedLimitKmph: 50,
      signalMode: 'MANUAL',
    });
  };

  const openAddModal = () => {
    setEditingCamera(null);
    resetForm();
    setShowModal(true);
  };

  return (
    <MainLayout>
      <div className="animate-fade-in">
        <div className="flex justify-between items-center mb-8">
          <div>
            <h1 className="text-3xl font-bold text-secondary-900">Camera Configuration</h1>
            <p className="text-secondary-600">Manage camera settings and signal states</p>
          </div>
          {hasRole(['ADMIN']) && (
            <button onClick={openAddModal} className="btn-primary">
              Add Camera
            </button>
          )}
        </div>

        {error && (
          <div className="mb-4 p-4 bg-red-100 text-red-700 rounded-lg">{error}</div>
        )}
        {success && (
          <div className="mb-4 p-4 bg-green-100 text-green-700 rounded-lg">{success}</div>
        )}

        {loading ? (
          <div className="text-center py-8">Loading cameras...</div>
        ) : cameras.length === 0 ? (
          <div className="text-center py-12 card">
            <p className="text-secondary-500">No cameras configured yet</p>
            {hasRole(['ADMIN']) && (
              <button onClick={openAddModal} className="btn-primary mt-4">
                Add Your First Camera
              </button>
            )}
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {cameras.map((camera) => (
              <div key={camera.cameraId} className="card p-6">
                <div className="flex justify-between items-start mb-4">
                  <div>
                    <h3 className="font-bold text-lg text-secondary-900">{camera.cameraId}</h3>
                    <p className="text-secondary-600">{camera.location}</p>
                  </div>
                  <span
                    className={`px-2 py-1 rounded text-xs font-medium ${
                      camera.isActive
                        ? 'bg-green-100 text-green-800'
                        : 'bg-gray-100 text-gray-800'
                    }`}
                  >
                    {camera.isActive ? 'Active' : 'Inactive'}
                  </span>
                </div>

                <div className="space-y-2 text-sm">
                  <p>
                    <span className="font-medium text-secondary-700">Source:</span>{' '}
                    {camera.sourceType}
                  </p>
                  <p>
                    <span className="font-medium text-secondary-700">Speed Limit:</span>{' '}
                    {camera.speedLimitKmph} km/h
                  </p>
                  <p>
                    <span className="font-medium text-secondary-700">Signal Mode:</span>{' '}
                    {camera.signalMode}
                  </p>

                  {camera.signalMode === 'MANUAL' && hasRole(['ADMIN', 'OFFICER']) && (
                    <div className="flex items-center mt-4 pt-4 border-t">
                      <span className="font-medium text-secondary-700 mr-3">Signal:</span>
                      <button
                        onClick={() =>
                          handleSignalToggle(camera.cameraId, camera.currentSignalState)
                        }
                        className={`px-4 py-2 rounded font-bold text-white transition-colors ${
                          camera.currentSignalState === 'RED'
                            ? 'bg-red-500 hover:bg-red-600'
                            : 'bg-green-500 hover:bg-green-600'
                        }`}
                      >
                        {camera.currentSignalState || 'GREEN'}
                      </button>
                    </div>
                  )}
                </div>

                {hasRole(['ADMIN']) && (
                  <div className="flex gap-2 mt-4 pt-4 border-t">
                    <button
                      onClick={() => handleEdit(camera)}
                      className="btn-secondary text-sm flex-1"
                    >
                      Edit
                    </button>
                    <button
                      onClick={() => handleDelete(camera.cameraId)}
                      className="btn-secondary text-sm text-red-600 hover:bg-red-50 flex-1"
                    >
                      Delete
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {/* Add/Edit Modal */}
        {showModal && (
          <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
            <div className="bg-white rounded-lg p-6 w-full max-w-md mx-4">
              <h2 className="text-xl font-bold mb-4">
                {editingCamera ? 'Edit Camera' : 'Add Camera'}
              </h2>
              <form onSubmit={handleSubmit} className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-secondary-700 mb-1">
                    Camera ID
                  </label>
                  <input
                    type="text"
                    name="cameraId"
                    value={form.cameraId}
                    onChange={handleInputChange}
                    className="input-field"
                    required
                    disabled={!!editingCamera}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-secondary-700 mb-1">
                    Location
                  </label>
                  <input
                    type="text"
                    name="location"
                    value={form.location}
                    onChange={handleInputChange}
                    className="input-field"
                    required
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-secondary-700 mb-1">
                    Description
                  </label>
                  <input
                    type="text"
                    name="description"
                    value={form.description}
                    onChange={handleInputChange}
                    className="input-field"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-secondary-700 mb-1">
                    Source Type
                  </label>
                  <select
                    name="sourceType"
                    value={form.sourceType}
                    onChange={handleInputChange}
                    className="input-field"
                  >
                    <option value="MP4">MP4 File</option>
                    <option value="RTSP">RTSP Stream</option>
                    <option value="WEBCAM">Webcam</option>
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-secondary-700 mb-1">
                    Speed Limit (km/h)
                  </label>
                  <input
                    type="number"
                    name="speedLimitKmph"
                    value={form.speedLimitKmph}
                    onChange={handleInputChange}
                    className="input-field"
                    min="0"
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-secondary-700 mb-1">
                    Signal Mode
                  </label>
                  <select
                    name="signalMode"
                    value={form.signalMode}
                    onChange={handleInputChange}
                    className="input-field"
                  >
                    <option value="MANUAL">Manual</option>
                    <option value="AUTO">Auto</option>
                  </select>
                </div>
                <div className="flex gap-3 pt-4">
                  <button
                    type="button"
                    onClick={() => setShowModal(false)}
                    className="btn-secondary flex-1"
                  >
                    Cancel
                  </button>
                  <button type="submit" className="btn-primary flex-1">
                    {editingCamera ? 'Update' : 'Create'}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};

export default CameraConfig;
