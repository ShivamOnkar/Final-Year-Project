import React, { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import axiosClient from '../api/axiosClient';
import MainLayout from '../components/Layout/MainLayout';
import { useAuth } from '../context/AuthContext';

const ViolationDetail = () => {
  const { id } = useParams();
  const navigate = useNavigate();
  const { hasRole } = useAuth();
  const [violation, setViolation] = useState(null);
  const [loading, setLoading] = useState(true);
  const [updating, setUpdating] = useState(false);
  const [newStatus, setNewStatus] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const fetchViolation = React.useCallback(async () => {
    try {
      const response = await axiosClient.get(`/violations/${id}`);
      setViolation(response.data.violation);
      setNewStatus(response.data.violation.status);
    } catch (err) {
      setError('Error fetching violation details');
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    fetchViolation();
  }, [fetchViolation]);

  const handleStatusUpdate = async () => {
    setUpdating(true);
    setError('');
    setSuccess('');

    try {
      await axiosClient.patch(`/violations/${id}`, { status: newStatus });
      setSuccess('Status updated successfully');
      fetchViolation();
    } catch (err) {
      setError(err.response?.data?.message || 'Error updating status');
    } finally {
      setUpdating(false);
    }
  };

  const getStatusBadge = (status) => {
    const styles = {
      PENDING: 'bg-warning-100 text-warning-700 border-warning-200',
      REVIEWED: 'bg-primary-100 text-primary-700 border-primary-200',
      FINED: 'bg-danger-100 text-danger-700 border-danger-200',
      DISMISSED: 'bg-success-100 text-success-700 border-success-200'
    };
    return styles[status] || 'bg-gray-100 text-gray-700 border-gray-200';
  };

  if (loading) {
    return (
      <MainLayout>
        <div className="flex justify-center items-center h-[80vh]">
          <div className="flex flex-col items-center space-y-4">
            <svg className="animate-spin h-12 w-12 text-primary-600" fill="none" viewBox="0 0 24 24">
              <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
              <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
            </svg>
            <p className="text-secondary-600 font-medium">Loading violation details...</p>
          </div>
        </div>
      </MainLayout>
    );
  }

  if (!violation) {
    return (
      <MainLayout>
        <div className="max-w-2xl">
          <div className="mb-6 p-4 bg-danger-50 border border-danger-200 text-danger-700 rounded-lg">
            Violation not found
          </div>
          <button
            onClick={() => navigate('/violations')}
            className="btn-secondary inline-flex items-center"
          >
            <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
            </svg>
            Back to Violations
          </button>
        </div>
      </MainLayout>
    );
  }

  const canEdit = hasRole(['ADMIN', 'OFFICER']);

  return (
    <MainLayout>
      <div className="animate-fade-in">
        <button
          onClick={() => navigate('/violations')}
          className="mb-6 inline-flex items-center text-secondary-600 hover:text-secondary-900 font-medium transition-colors"
        >
          <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
          Back to Violations
        </button>

        <div className="mb-8">
          <h1 className="text-3xl font-bold text-secondary-900 mb-2">Violation Details</h1>
          <p className="text-secondary-600">Detailed information about the traffic violation</p>
        </div>

        {error && (
          <div className="mb-6 p-4 bg-danger-50 border border-danger-200 text-danger-700 rounded-lg flex items-start animate-slide-down">
            <svg className="w-5 h-5 mr-3 flex-shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clipRule="evenodd" />
            </svg>
            <span>{error}</span>
          </div>
        )}

        {success && (
          <div className="mb-6 p-4 bg-success-50 border border-success-200 text-success-700 rounded-lg flex items-start animate-slide-down">
            <svg className="w-5 h-5 mr-3 flex-shrink-0 mt-0.5" fill="currentColor" viewBox="0 0 20 20">
              <path fillRule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zm3.707-9.293a1 1 0 00-1.414-1.414L9 10.586 7.707 9.293a1 1 0 00-1.414 1.414l2 2a1 1 0 001.414 0l4-4z" clipRule="evenodd" />
            </svg>
            <span>{success}</span>
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Main Information */}
          <div className="lg:col-span-2">
            <div className="card p-6">
              <div className="mb-6">
                <h2 className="text-xl font-bold text-secondary-900">Violation Information</h2>
                <div className="mt-2 h-px bg-gray-200"></div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <p className="text-sm font-medium text-secondary-500 mb-1">License Plate</p>
                  <p className="text-2xl font-bold text-secondary-900">{violation.licensePlate}</p>
                </div>

                <div>
                  <p className="text-sm font-medium text-secondary-500 mb-1">Violation Type</p>
                  <p className="text-lg font-semibold text-secondary-900">{violation.violationType.replace('_', ' ')}</p>
                </div>

                <div className="md:col-span-2">
                  <p className="text-sm font-medium text-secondary-500 mb-1">Location</p>
                  <div className="flex items-start">
                    <svg className="w-5 h-5 text-secondary-400 mr-2 mt-0.5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                    </svg>
                    <p className="text-secondary-900">{violation.location}</p>
                  </div>
                </div>

                <div>
                  <p className="text-sm font-medium text-secondary-500 mb-1">Date & Time</p>
                  <div className="flex items-center">
                    <svg className="w-5 h-5 text-secondary-400 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
                    </svg>
                    <p className="text-secondary-900">{new Date(violation.timestamp).toLocaleString()}</p>
                  </div>
                </div>

                <div>
                  <p className="text-sm font-medium text-secondary-500 mb-1">Status</p>
                  <span className={`inline-flex items-center px-3 py-1 rounded-full text-sm font-semibold border ${getStatusBadge(violation.status)}`}>
                    {violation.status}
                  </span>
                </div>

                {violation.notes && (
                  <div className="md:col-span-2">
                    <p className="text-sm font-medium text-secondary-500 mb-1">Notes</p>
                    <p className="text-secondary-900 bg-gray-50 p-3 rounded-lg">{violation.notes}</p>
                  </div>
                )}

                <div>
                  <p className="text-sm font-medium text-secondary-500 mb-1">Created By</p>
                  <div className="flex items-center">
                    <div className="w-8 h-8 bg-primary-600 rounded-full flex items-center justify-center text-white font-bold text-xs mr-2">
                      {violation.createdBy?.name?.charAt(0).toUpperCase()}
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-secondary-900">{violation.createdBy?.name}</p>
                      <p className="text-xs text-secondary-500">{violation.createdBy?.role}</p>
                    </div>
                  </div>
                </div>

                <div>
                  <p className="text-sm font-medium text-secondary-500 mb-1">Created At</p>
                  <p className="text-secondary-900">{new Date(violation.createdAt).toLocaleString()}</p>
                </div>
              </div>
            </div>
          </div>

          {/* Sidebar */}
          <div className="space-y-6">
            {violation.imagePath && (
              <div className="card p-6">
                <h2 className="text-lg font-bold text-secondary-900 mb-4">Evidence Image</h2>
                <img
                  src={`http://localhost:5001${violation.imagePath}`}
                  alt="Violation evidence"
                  className="w-full rounded-lg shadow-medium"
                  onError={(e) => {
                    e.target.style.display = 'none';
                  }}
                />
              </div>
            )}

            {canEdit && (
              <div className="card p-6">
                <h2 className="text-lg font-bold text-secondary-900 mb-4">Update Status</h2>

                <div className="mb-4">
                  <label htmlFor="status" className="block text-sm font-medium text-secondary-700 mb-2">
                    Status
                  </label>
                  <select
                    id="status"
                    value={newStatus}
                    onChange={(e) => setNewStatus(e.target.value)}
                    className="input-field"
                  >
                    <option value="PENDING">Pending</option>
                    <option value="REVIEWED">Reviewed</option>
                    <option value="FINED">Fined</option>
                    <option value="DISMISSED">Dismissed</option>
                  </select>
                </div>

                <button
                  onClick={handleStatusUpdate}
                  disabled={updating || newStatus === violation.status}
                  className="btn-primary w-full disabled:opacity-50 disabled:cursor-not-allowed inline-flex items-center justify-center"
                >
                  {updating ? (
                    <>
                      <svg className="animate-spin -ml-1 mr-2 h-5 w-5 text-white" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                      Updating...
                    </>
                  ) : (
                    <>
                      <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 5H6a2 2 0 00-2 2v11a2 2 0 002 2h11a2 2 0 002-2v-5m-1.414-9.414a2 2 0 112.828 2.828L11.828 15H9v-2.828l8.586-8.586z" />
                      </svg>
                      Update Status
                    </>
                  )}
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </MainLayout>
  );
};

export default ViolationDetail;
