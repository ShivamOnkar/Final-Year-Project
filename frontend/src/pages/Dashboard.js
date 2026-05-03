import React, { useState, useEffect } from 'react';
import { PieChart, Pie, Cell, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import axiosClient from '../api/axiosClient';
import MainLayout from '../components/Layout/MainLayout';
import LiveViolations from '../components/LiveViolations';

const COLORS = ['#4F46E5', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6', '#06B6D4'];

const StatCard = ({ title, value, icon, color, bgColor }) => (
  <div className="stat-card group hover:scale-105">
    <div className="flex justify-between items-start">
      <div className="flex-1">
        <p className="text-sm font-medium text-secondary-600 mb-2">
          {title}
        </p>
        <h3 className={`text-3xl font-bold ${color}`}>
          {value}
        </h3>
      </div>
      <div className={`${bgColor} p-3 rounded-xl transition-all duration-200 group-hover:scale-110`}>
        {icon}
      </div>
    </div>
  </div>
);

const Dashboard = () => {
  const [loading, setLoading] = useState(true);
  const [dashboardData, setDashboardData] = useState(null);

  useEffect(() => {
    fetchDashboardData();
  }, []);

  const fetchDashboardData = async () => {
    try {
      const response = await axiosClient.get('/dashboard/summary');
      setDashboardData(response.data.data);
    } catch (error) {
      console.error('Error fetching dashboard data:', error);
    } finally {
      setLoading(false);
    }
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
            <p className="text-secondary-600 font-medium">Loading dashboard...</p>
          </div>
        </div>
      </MainLayout>
    );
  }

  const violationTypeData = dashboardData?.countByType.map(item => ({
    name: item._id,
    value: item.count
  })) || [];

  const violationsByDayData = dashboardData?.violationsByDay.map(item => ({
    date: item._id,
    count: item.count
  })) || [];

  const topLocationsData = dashboardData?.topLocations.map(item => ({
    location: item._id,
    count: item.count
  })) || [];

  return (
    <MainLayout>
      <div className="animate-fade-in">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-secondary-900 mb-2">Dashboard Overview</h1>
          <p className="text-secondary-600">Monitor traffic violations and system statistics</p>
        </div>

        {/* Stats Grid */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
          <StatCard
            title="Total Violations"
            value={dashboardData?.totalViolations || 0}
            icon={
              <svg className="w-8 h-8 text-danger-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z" />
              </svg>
            }
            color="text-danger-600"
            bgColor="bg-danger-100"
          />

          <StatCard
            title="Today"
            value={dashboardData?.violationsToday || 0}
            icon={
              <svg className="w-8 h-8 text-primary-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8 7V3m8 4V3m-9 8h10M5 21h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v12a2 2 0 002 2z" />
              </svg>
            }
            color="text-primary-600"
            bgColor="bg-primary-100"
          />

          <StatCard
            title="This Week"
            value={dashboardData?.violationsThisWeek || 0}
            icon={
              <svg className="w-8 h-8 text-success-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
              </svg>
            }
            color="text-success-600"
            bgColor="bg-success-100"
          />

          <StatCard
            title="This Month"
            value={dashboardData?.violationsThisMonth || 0}
            icon={
              <svg className="w-8 h-8 text-warning-600" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 19v-6a2 2 0 00-2-2H5a2 2 0 00-2 2v6a2 2 0 002 2h2a2 2 0 002-2zm0 0V9a2 2 0 012-2h2a2 2 0 012 2v10m-6 0a2 2 0 002 2h2a2 2 0 002-2m0 0V5a2 2 0 012-2h2a2 2 0 012 2v14a2 2 0 01-2 2h-2a2 2 0 01-2-2z" />
              </svg>
            }
            color="text-warning-600"
            bgColor="bg-warning-100"
          />
        </div>

        {/* Charts Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
          {/* Violations by Type */}
          <div className="card p-6 animate-slide-up">
            <h2 className="text-xl font-bold text-secondary-900 mb-4">Violations by Type</h2>
            {violationTypeData.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <PieChart>
                  <Pie
                    data={violationTypeData}
                    cx="50%"
                    cy="50%"
                    labelLine={false}
                    label={({ name, percent }) => `${name} (${(percent * 100).toFixed(0)}%)`}
                    outerRadius={80}
                    fill="#8884d8"
                    dataKey="value"
                  >
                    {violationTypeData.map((entry, index) => (
                      <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                </PieChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-[300px] text-secondary-500">
                <p>No data available</p>
              </div>
            )}
          </div>

          {/* Violations Last 7 Days */}
          <div className="card p-6 animate-slide-up">
            <h2 className="text-xl font-bold text-secondary-900 mb-4">Violations Last 7 Days</h2>
            {violationsByDayData.length > 0 ? (
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={violationsByDayData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                  <XAxis dataKey="date" stroke="#6b7280" style={{ fontSize: '12px' }} />
                  <YAxis stroke="#6b7280" style={{ fontSize: '12px' }} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#ffffff',
                      border: '1px solid #e5e7eb',
                      borderRadius: '8px',
                      boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'
                    }}
                  />
                  <Legend />
                  <Bar dataKey="count" fill="#4F46E5" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex items-center justify-center h-[300px] text-secondary-500">
                <p>No data available</p>
              </div>
            )}
          </div>
        </div>

        {/* Top Locations */}
        <div className="card p-6 animate-slide-up">
          <h2 className="text-xl font-bold text-secondary-900 mb-4">Top 5 Locations</h2>
          {topLocationsData.length > 0 ? (
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={topLocationsData} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
                <XAxis type="number" stroke="#6b7280" style={{ fontSize: '12px' }} />
                <YAxis dataKey="location" type="category" width={150} stroke="#6b7280" style={{ fontSize: '12px' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#ffffff',
                    border: '1px solid #e5e7eb',
                    borderRadius: '8px',
                    boxShadow: '0 4px 6px -1px rgb(0 0 0 / 0.1)'
                  }}
                />
                <Legend />
                <Bar dataKey="count" fill="#10B981" radius={[0, 8, 8, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="flex items-center justify-center h-[300px] text-secondary-500">
              <p>No data available</p>
            </div>
          )}
        </div>

        {/* Live Violations Feed */}
        <div className="mt-6">
          <LiveViolations onNewViolation={() => fetchDashboardData()} />
        </div>
      </div>
    </MainLayout>
  );
};

export default Dashboard;
