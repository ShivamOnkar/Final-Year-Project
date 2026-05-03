import React, { useState, useEffect, useCallback } from 'react';
import axiosClient from '../api/axiosClient';
import MainLayout from '../components/Layout/MainLayout';
import { useAuth } from '../context/AuthContext';

const Challans = () => {
  const [challans, setChallans] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [statusFilter, setStatusFilter] = useState('');
  const [plateFilter, setPlateFilter] = useState('');
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const { hasRole } = useAuth();

  const fetchChallans = useCallback(async () => {
    try {
      const params = { page, limit: 10 };
      if (statusFilter) params.status = statusFilter;
      if (plateFilter) params.plateText = plateFilter;

      const response = await axiosClient.get('/challans', { params });
      setChallans(response.data.challans);
      setTotalPages(response.data.pagination.pages);
    } catch (err) {
      console.error('Error fetching challans:', err);
      setError('Failed to load challans');
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, plateFilter]);

  const fetchStats = useCallback(async () => {
    try {
      const response = await axiosClient.get('/challans/stats');
      setStats(response.data.stats);
    } catch (err) {
      console.error('Error fetching stats:', err);
    }
  }, []);

  useEffect(() => {
    fetchChallans();
    fetchStats();
  }, [fetchChallans, fetchStats]);

  const handleStatusUpdate = async (id, newStatus) => {
    setError('');
    setSuccess('');
    try {
      await axiosClient.patch(`/challans/${id}`, { status: newStatus });
      setSuccess(`Challan marked as ${newStatus}`);
      fetchChallans();
      fetchStats();
    } catch (error) {
      setError('Failed to update challan status');
    }
  };

  const handleSearch = (e) => {
    e.preventDefault();
    setPage(1);
    fetchChallans();
  };

  const getStatusBadge = (status) => {
    const styles = {
      UNPAID: 'bg-red-100 text-red-800 border-red-200',
      PAID: 'bg-green-100 text-green-800 border-green-200',
      CANCELLED: 'bg-gray-100 text-gray-800 border-gray-200',
    };
    return styles[status] || 'bg-gray-100 text-gray-800 border-gray-200';
  };

  const formatDate = (date) => {
    return new Date(date).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
    });
  };

  const formatAmount = (amount) => {
    return new Intl.NumberFormat('en-IN', {
      style: 'currency',
      currency: 'INR',
      maximumFractionDigits: 0,
    }).format(amount);
  };

  return (
    <MainLayout>
      <div className="animate-fade-in">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-secondary-900">Challans / Fines</h1>
          <p className="text-secondary-600">Manage traffic violation challans</p>
        </div>

        {/* Stats Cards */}
        {stats && (
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
            <div className="card p-4">
              <p className="text-sm text-secondary-500">Total Challans</p>
              <p className="text-2xl font-bold text-secondary-900">{stats.total.count}</p>
            </div>
            <div className="card p-4">
              <p className="text-sm text-secondary-500">Pending Amount</p>
              <p className="text-2xl font-bold text-red-600">
                {formatAmount(stats.total.pendingAmount)}
              </p>
            </div>
            <div className="card p-4">
              <p className="text-sm text-secondary-500">Collected Amount</p>
              <p className="text-2xl font-bold text-green-600">
                {formatAmount(stats.total.collectedAmount)}
              </p>
            </div>
            <div className="card p-4">
              <p className="text-sm text-secondary-500">Unpaid Challans</p>
              <p className="text-2xl font-bold text-orange-600">{stats.unpaid.count}</p>
            </div>
          </div>
        )}

        {error && (
          <div className="mb-4 p-4 bg-red-100 text-red-700 rounded-lg">{error}</div>
        )}
        {success && (
          <div className="mb-4 p-4 bg-green-100 text-green-700 rounded-lg">{success}</div>
        )}

        {/* Filters */}
        <div className="flex flex-wrap gap-4 mb-6">
          <select
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="input-field w-48"
          >
            <option value="">All Status</option>
            <option value="UNPAID">Unpaid</option>
            <option value="PAID">Paid</option>
            <option value="CANCELLED">Cancelled</option>
          </select>

          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="text"
              placeholder="Search by plate..."
              value={plateFilter}
              onChange={(e) => setPlateFilter(e.target.value)}
              className="input-field w-48"
            />
            <button type="submit" className="btn-secondary">
              Search
            </button>
          </form>
        </div>

        {/* Table */}
        {loading ? (
          <div className="text-center py-8">Loading challans...</div>
        ) : challans.length === 0 ? (
          <div className="text-center py-12 card">
            <p className="text-secondary-500">No challans found</p>
          </div>
        ) : (
          <div className="card overflow-hidden">
            <table className="min-w-full divide-y divide-gray-200">
              <thead className="bg-gray-50">
                <tr>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Challan ID
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Plate
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Violation
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Amount
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Status
                  </th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                    Date
                  </th>
                  {hasRole(['ADMIN', 'OFFICER']) && (
                    <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase tracking-wider">
                      Actions
                    </th>
                  )}
                </tr>
              </thead>
              <tbody className="bg-white divide-y divide-gray-200">
                {challans.map((challan) => (
                  <tr key={challan._id} className="hover:bg-gray-50">
                    <td className="px-6 py-4 whitespace-nowrap font-mono text-sm">
                      {challan.challanId}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap font-bold text-secondary-900">
                      {challan.plateText || 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm">
                      {challan.violationId?.violationType || 'N/A'}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap font-medium">
                      {formatAmount(challan.amount)}
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap">
                      <span
                        className={`px-2 py-1 rounded text-xs font-medium border ${getStatusBadge(
                          challan.status
                        )}`}
                      >
                        {challan.status}
                      </span>
                    </td>
                    <td className="px-6 py-4 whitespace-nowrap text-sm text-gray-500">
                      {formatDate(challan.generatedAt)}
                    </td>
                    {hasRole(['ADMIN', 'OFFICER']) && (
                      <td className="px-6 py-4 whitespace-nowrap text-sm">
                        <div className="flex gap-2">
                          {challan.status === 'UNPAID' && (
                            <button
                              onClick={() => handleStatusUpdate(challan._id, 'PAID')}
                              className="text-green-600 hover:text-green-900 font-medium"
                            >
                              Mark Paid
                            </button>
                          )}
                          {challan.status !== 'CANCELLED' && (
                            <button
                              onClick={() => handleStatusUpdate(challan._id, 'CANCELLED')}
                              className="text-red-600 hover:text-red-900 font-medium"
                            >
                              Cancel
                            </button>
                          )}
                        </div>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>

            {/* Pagination */}
            <div className="px-6 py-4 flex justify-between items-center border-t bg-gray-50">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="btn-secondary disabled:opacity-50"
              >
                Previous
              </button>
              <span className="text-sm text-gray-600">
                Page {page} of {totalPages}
              </span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page === totalPages}
                className="btn-secondary disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        )}
      </div>
    </MainLayout>
  );
};

export default Challans;
