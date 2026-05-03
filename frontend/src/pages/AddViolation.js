import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import axiosClient from '../api/axiosClient';
import MainLayout from '../components/Layout/MainLayout';

const AddViolation = () => {
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [formData, setFormData] = useState({
    licensePlate: '',
    violationType: '',
    location: '',
    timestamp: new Date().toISOString().slice(0, 16),
    notes: ''
  });

  const [selectedFile, setSelectedFile] = useState(null);

  const handleChange = (field, value) => {
    setFormData(prev => ({ ...prev, [field]: value }));
  };

  const handleFileChange = (event) => {
    setSelectedFile(event.target.files[0]);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSuccess('');
    setLoading(true);

    try {
      const data = new FormData();
      data.append('licensePlate', formData.licensePlate.toUpperCase());
      data.append('violationType', formData.violationType);
      data.append('location', formData.location);
      data.append('timestamp', formData.timestamp);
      if (formData.notes) {
        data.append('notes', formData.notes);
      }
      if (selectedFile) {
        data.append('image', selectedFile);
      }

      await axiosClient.post('/violations', data, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      });

      setSuccess('Violation created successfully!');
      setTimeout(() => {
        navigate('/violations');
      }, 2000);
    } catch (err) {
      setError(err.response?.data?.message || 'Error creating violation');
    } finally {
      setLoading(false);
    }
  };

  return (
    <MainLayout>
      <div className="animate-fade-in">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-secondary-900 mb-2">Add New Violation</h1>
          <p className="text-secondary-600">Record a new traffic violation in the system</p>
        </div>

        <div className="max-w-3xl">
          <div className="card p-8">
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

            <form onSubmit={handleSubmit} className="space-y-6">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
                <div>
                  <label htmlFor="licensePlate" className="block text-sm font-medium text-secondary-700 mb-2">
                    License Plate <span className="text-danger-500">*</span>
                  </label>
                  <input
                    id="licensePlate"
                    type="text"
                    required
                    value={formData.licensePlate}
                    onChange={(e) => handleChange('licensePlate', e.target.value)}
                    placeholder="e.g., ABC1234"
                    className="input-field uppercase"
                  />
                </div>

                <div>
                  <label htmlFor="violationType" className="block text-sm font-medium text-secondary-700 mb-2">
                    Violation Type <span className="text-danger-500">*</span>
                  </label>
                  <select
                    id="violationType"
                    required
                    value={formData.violationType}
                    onChange={(e) => handleChange('violationType', e.target.value)}
                    className="input-field"
                  >
                    <option value="">Select violation type</option>
                    <option value="HELMET">No Helmet</option>
                    <option value="TRIPLE_RIDE">Triple Ride</option>
                    <option value="RED_LIGHT">Red Light</option>
                    <option value="OVERSPEED">Overspeed</option>
                    <option value="WRONG_LANE">Wrong Lane</option>
                    <option value="OTHER">Other</option>
                  </select>
                </div>
              </div>

              <div>
                <label htmlFor="location" className="block text-sm font-medium text-secondary-700 mb-2">
                  Location <span className="text-danger-500">*</span>
                </label>
                <input
                  id="location"
                  type="text"
                  required
                  value={formData.location}
                  onChange={(e) => handleChange('location', e.target.value)}
                  placeholder="e.g., Main Street & 5th Avenue"
                  className="input-field"
                />
              </div>

              <div>
                <label htmlFor="timestamp" className="block text-sm font-medium text-secondary-700 mb-2">
                  Date & Time <span className="text-danger-500">*</span>
                </label>
                <input
                  id="timestamp"
                  type="datetime-local"
                  required
                  value={formData.timestamp}
                  onChange={(e) => handleChange('timestamp', e.target.value)}
                  className="input-field"
                />
              </div>

              <div>
                <label htmlFor="notes" className="block text-sm font-medium text-secondary-700 mb-2">
                  Notes (Optional)
                </label>
                <textarea
                  id="notes"
                  rows={3}
                  value={formData.notes}
                  onChange={(e) => handleChange('notes', e.target.value)}
                  placeholder="Additional information about the violation"
                  className="input-field resize-none"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-secondary-700 mb-2">
                  Upload Image (Optional)
                </label>
                <div className="flex items-center space-x-4">
                  <label className="flex items-center px-4 py-2.5 bg-white border-2 border-gray-300 rounded-lg cursor-pointer hover:border-primary-500 hover:bg-primary-50 transition-all duration-200">
                    <svg className="w-5 h-5 text-secondary-600 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M7 16a4 4 0 01-.88-7.903A5 5 0 1115.9 6L16 6a5 5 0 011 9.9M15 13l-3-3m0 0l-3 3m3-3v12" />
                    </svg>
                    <span className="text-sm font-medium text-secondary-700">Choose File</span>
                    <input
                      type="file"
                      className="hidden"
                      accept="image/*"
                      onChange={handleFileChange}
                    />
                  </label>
                  {selectedFile && (
                    <div className="flex items-center text-sm text-secondary-600">
                      <svg className="w-5 h-5 text-success-500 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
                      </svg>
                      <span className="font-medium">{selectedFile.name}</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="flex items-center space-x-4 pt-4 border-t border-gray-200">
                <button
                  type="submit"
                  disabled={loading}
                  className="btn-primary px-6 py-3 disabled:opacity-50 disabled:cursor-not-allowed inline-flex items-center"
                >
                  {loading ? (
                    <>
                      <svg className="animate-spin -ml-1 mr-2 h-5 w-5 text-white" fill="none" viewBox="0 0 24 24">
                        <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                        <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                      </svg>
                      Creating...
                    </>
                  ) : (
                    <>
                      <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7H5a2 2 0 00-2 2v9a2 2 0 002 2h14a2 2 0 002-2V9a2 2 0 00-2-2h-3m-1 4l-3 3m0 0l-3-3m3 3V4" />
                      </svg>
                      Create Violation
                    </>
                  )}
                </button>

                <button
                  type="button"
                  onClick={() => navigate('/violations')}
                  disabled={loading}
                  className="btn-secondary px-6 py-3 disabled:opacity-50 disabled:cursor-not-allowed"
                >
                  Cancel
                </button>
              </div>
            </form>
          </div>
        </div>
      </div>
    </MainLayout>
  );
};

export default AddViolation;
