import React, { useState, useEffect, useCallback, useRef } from 'react';
import axiosClient from '../api/axiosClient';
import MainLayout from '../components/Layout/MainLayout';
import { useSocket } from '../context/SocketContext';

const VideoAnalysis = () => {
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [currentJob, setCurrentJob] = useState(null);
  const [jobs, setJobs] = useState([]);
  const [error, setError] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const fileInputRef = useRef(null);
  const { socket } = useSocket();

  const fetchJobs = useCallback(async () => {
    try {
      const response = await axiosClient.get('/video/jobs');
      setJobs(response.data.jobs || []);
    } catch (err) {
      console.error('Error fetching jobs:', err);
    }
  }, []);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  useEffect(() => {
    if (socket) {
      socket.on('video:status', (data) => {
        console.log('Video status update:', data);
        setCurrentJob((prev) => (prev?.id === data.jobId ? { ...prev, ...data } : prev));
        fetchJobs();
      });

      socket.on('video:progress', (data) => {
        setCurrentJob((prev) =>
          prev?.id === data.jobId
            ? { ...prev, framesProcessed: data.framesProcessed, violationsFound: data.violationsFound }
            : prev
        );
      });

      socket.on('video:violation', (data) => {
        setCurrentJob((prev) =>
          prev?.id === data.jobId ? { ...prev, violationsFound: data.count } : prev
        );
      });

      return () => {
        socket.off('video:status');
        socket.off('video:progress');
        socket.off('video:violation');
      };
    }
  }, [socket, fetchJobs]);

  const handleDrag = (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (e.type === 'dragenter' || e.type === 'dragover') {
      setDragActive(true);
    } else if (e.type === 'dragleave') {
      setDragActive(false);
    }
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setDragActive(false);
    if (e.dataTransfer.files && e.dataTransfer.files[0]) {
      handleFileSelect(e.dataTransfer.files[0]);
    }
  };

  const handleFileSelect = (selectedFile) => {
    const validTypes = ['video/mp4', 'video/avi', 'video/mkv', 'video/mov', 'video/webm'];
    if (!validTypes.includes(selectedFile.type) && !selectedFile.name.match(/\.(mp4|avi|mkv|mov|webm)$/i)) {
      setError('Please select a valid video file (MP4, AVI, MKV, MOV, WebM)');
      return;
    }
    setError('');
    setFile(selectedFile);
  };

  const handleUpload = async () => {
    if (!file) {
      setError('Please select a video file');
      return;
    }

    setUploading(true);
    setError('');

    const formData = new FormData();
    formData.append('video', file);

    try {
      const response = await axiosClient.post('/video/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      });

      setCurrentJob({
        id: response.data.jobId,
        status: 'queued',
        cameraId: response.data.cameraId,
        originalName: response.data.filename,
        framesProcessed: 0,
        violationsFound: 0
      });

      setFile(null);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      fetchJobs();
    } catch (err) {
      setError(err.response?.data?.message || 'Failed to upload video');
    } finally {
      setUploading(false);
    }
  };

  const handleCancel = async (jobId) => {
    try {
      await axiosClient.post(`/video/cancel/${jobId}`);
      fetchJobs();
    } catch (err) {
      setError('Failed to cancel job');
    }
  };

  const getStatusColor = (status) => {
    switch (status) {
      case 'completed':
        return 'bg-green-100 text-green-800';
      case 'processing':
        return 'bg-blue-100 text-blue-800';
      case 'queued':
        return 'bg-yellow-100 text-yellow-800';
      case 'failed':
        return 'bg-red-100 text-red-800';
      case 'cancelled':
        return 'bg-gray-100 text-gray-800';
      default:
        return 'bg-gray-100 text-gray-800';
    }
  };

  const formatDuration = (seconds) => {
    if (!seconds) return '-';
    if (seconds < 60) return `${seconds.toFixed(1)}s`;
    return `${Math.floor(seconds / 60)}m ${(seconds % 60).toFixed(0)}s`;
  };

  return (
    <MainLayout>
      <div className="animate-fade-in">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-secondary-900">Video Analysis</h1>
          <p className="text-secondary-600">Upload videos for AI-powered violation detection</p>
        </div>

        {error && (
          <div className="mb-4 p-4 bg-red-100 text-red-700 rounded-lg">{error}</div>
        )}

        {/* Upload Section */}
        <div className="card p-6 mb-6">
          <h2 className="text-xl font-bold text-secondary-900 mb-4">Upload Video</h2>

          <div
            className={`border-2 border-dashed rounded-lg p-8 text-center transition-colors ${
              dragActive
                ? 'border-primary-500 bg-primary-50'
                : 'border-gray-300 hover:border-primary-400'
            }`}
            onDragEnter={handleDrag}
            onDragLeave={handleDrag}
            onDragOver={handleDrag}
            onDrop={handleDrop}
          >
            <svg
              className="mx-auto h-12 w-12 text-gray-400 mb-4"
              stroke="currentColor"
              fill="none"
              viewBox="0 0 48 48"
            >
              <path
                d="M28 8H12a4 4 0 00-4 4v20m32-12v8m0 0v8a4 4 0 01-4 4H12a4 4 0 01-4-4v-4m32-4l-3.172-3.172a4 4 0 00-5.656 0L28 28M8 32l9.172-9.172a4 4 0 015.656 0L28 28m0 0l4 4m4-24h8m-4-4v8m-12 4h.02"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>

            {file ? (
              <div className="mb-4">
                <p className="text-lg font-medium text-secondary-900">{file.name}</p>
                <p className="text-sm text-secondary-500">
                  {(file.size / (1024 * 1024)).toFixed(2)} MB
                </p>
              </div>
            ) : (
              <div className="mb-4">
                <p className="text-lg font-medium text-secondary-700">
                  Drag and drop a video file here
                </p>
                <p className="text-sm text-secondary-500">or click to select a file</p>
              </div>
            )}

            <input
              ref={fileInputRef}
              type="file"
              accept="video/*,.mp4,.avi,.mkv,.mov,.webm"
              onChange={(e) => e.target.files[0] && handleFileSelect(e.target.files[0])}
              className="hidden"
              id="video-upload"
            />

            <label
              htmlFor="video-upload"
              className="btn-secondary cursor-pointer inline-block"
            >
              Select Video
            </label>
          </div>

          <div className="mt-4 flex justify-end">
            <button
              onClick={handleUpload}
              disabled={!file || uploading}
              className="btn-primary disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {uploading ? (
                <span className="flex items-center">
                  <svg
                    className="animate-spin -ml-1 mr-2 h-4 w-4"
                    fill="none"
                    viewBox="0 0 24 24"
                  >
                    <circle
                      className="opacity-25"
                      cx="12"
                      cy="12"
                      r="10"
                      stroke="currentColor"
                      strokeWidth="4"
                    />
                    <path
                      className="opacity-75"
                      fill="currentColor"
                      d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
                    />
                  </svg>
                  Uploading...
                </span>
              ) : (
                'Start Analysis'
              )}
            </button>
          </div>
        </div>

        {/* Current Job Progress */}
        {currentJob && currentJob.status === 'processing' && (
          <div className="card p-6 mb-6 border-l-4 border-l-primary-500">
            <div className="flex justify-between items-start mb-4">
              <div>
                <h3 className="text-lg font-bold text-secondary-900">Processing Video</h3>
                <p className="text-secondary-600">{currentJob.originalName}</p>
              </div>
              <span className={`px-3 py-1 rounded-full text-sm font-medium ${getStatusColor(currentJob.status)}`}>
                {currentJob.status}
              </span>
            </div>

            <div className="grid grid-cols-2 gap-4 mb-4">
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-secondary-500">Frames Processed</p>
                <p className="text-2xl font-bold text-secondary-900">{currentJob.framesProcessed || 0}</p>
              </div>
              <div className="bg-gray-50 p-4 rounded-lg">
                <p className="text-sm text-secondary-500">Violations Found</p>
                <p className="text-2xl font-bold text-red-600">{currentJob.violationsFound || 0}</p>
              </div>
            </div>

            <div className="flex items-center">
              <div className="flex-1 bg-gray-200 rounded-full h-2 mr-4">
                <div
                  className="bg-primary-600 h-2 rounded-full transition-all duration-300"
                  style={{ width: '100%' }}
                />
              </div>
              <span className="text-sm text-secondary-500">
                <svg className="animate-spin h-4 w-4 text-primary-600 inline mr-1" fill="none" viewBox="0 0 24 24">
                  <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
                  <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z" />
                </svg>
                Analyzing...
              </span>
            </div>
          </div>
        )}

        {/* Job History */}
        <div className="card overflow-hidden">
          <div className="px-6 py-4 border-b border-gray-200">
            <h2 className="text-xl font-bold text-secondary-900">Processing History</h2>
          </div>

          {jobs.length === 0 ? (
            <div className="p-8 text-center text-secondary-500">
              No videos have been processed yet
            </div>
          ) : (
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Video
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Camera ID
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Status
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Frames
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Violations
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap">
                      <p className="font-medium text-secondary-900">{job.originalName}</p>
                      <p className="text-xs text-secondary-500">{job.id.slice(0, 8)}...</p>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap font-mono text-sm">
                      {job.cameraId}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(job.status)}`}>
                        {job.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm">
                      {job.framesProcessed || 0}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span className={`font-medium ${job.violationsFound > 0 ? 'text-red-600' : 'text-gray-500'}`}>
                        {job.violationsFound || 0}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      {job.status === 'processing' && (
                        <button
                          onClick={() => handleCancel(job.id)}
                          className="text-red-600 hover:text-red-800 text-sm font-medium"
                        >
                          Cancel
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>

        {/* Info Box */}
        <div className="mt-6 p-4 bg-blue-50 rounded-lg border border-blue-200">
          <h3 className="font-medium text-blue-800 mb-2">How it works</h3>
          <ul className="text-sm text-blue-700 space-y-1">
            <li>1. Upload a video file (MP4, AVI, MKV, MOV, WebM - max 500MB)</li>
            <li>2. The AI system will analyze the video for traffic violations</li>
            <li>3. Detected violations will appear in the Dashboard in real-time</li>
            <li>4. Challans are automatically generated for violations with detected plates</li>
          </ul>
        </div>
      </div>
    </MainLayout>
  );
};

export default VideoAnalysis;
