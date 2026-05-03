const Violation = require('../models/Violation');

// @desc    Get dashboard summary statistics
// @route   GET /api/dashboard/summary
// @access  Private
const getDashboardSummary = async (req, res) => {
  try {
    // Total violations
    const totalViolations = await Violation.countDocuments();

    // Count by violation type
    const countByType = await Violation.aggregate([
      {
        $group: {
          _id: '$violationType',
          count: { $sum: 1 }
        }
      },
      {
        $sort: { count: -1 }
      }
    ]);

    // Count by status
    const countByStatus = await Violation.aggregate([
      {
        $group: {
          _id: '$status',
          count: { $sum: 1 }
        }
      }
    ]);

    // Violations today
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const violationsToday = await Violation.countDocuments({
      timestamp: { $gte: today }
    });

    // Violations this week
    const weekAgo = new Date();
    weekAgo.setDate(weekAgo.getDate() - 7);
    const violationsThisWeek = await Violation.countDocuments({
      timestamp: { $gte: weekAgo }
    });

    // Violations this month
    const monthAgo = new Date();
    monthAgo.setMonth(monthAgo.getMonth() - 1);
    const violationsThisMonth = await Violation.countDocuments({
      timestamp: { $gte: monthAgo }
    });

    // Top locations
    const topLocations = await Violation.aggregate([
      {
        $group: {
          _id: '$location',
          count: { $sum: 1 }
        }
      },
      {
        $sort: { count: -1 }
      },
      {
        $limit: 5
      }
    ]);

    // Recent violations (last 7 days by date)
    const sevenDaysAgo = new Date();
    sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);

    const violationsByDay = await Violation.aggregate([
      {
        $match: {
          timestamp: { $gte: sevenDaysAgo }
        }
      },
      {
        $group: {
          _id: {
            $dateToString: { format: '%Y-%m-%d', date: '$timestamp' }
          },
          count: { $sum: 1 }
        }
      },
      {
        $sort: { _id: 1 }
      }
    ]);

    res.status(200).json({
      success: true,
      data: {
        totalViolations,
        violationsToday,
        violationsThisWeek,
        violationsThisMonth,
        countByType,
        countByStatus,
        topLocations,
        violationsByDay
      }
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error fetching dashboard data',
      error: error.message
    });
  }
};

// @desc    Get violations statistics by date range
// @route   GET /api/dashboard/stats
// @access  Private
const getStatsByDateRange = async (req, res) => {
  try {
    const { dateFrom, dateTo } = req.query;

    const query = {};
    if (dateFrom || dateTo) {
      query.timestamp = {};
      if (dateFrom) {
        query.timestamp.$gte = new Date(dateFrom);
      }
      if (dateTo) {
        query.timestamp.$lte = new Date(dateTo);
      }
    }

    const stats = await Violation.aggregate([
      { $match: query },
      {
        $facet: {
          byType: [
            {
              $group: {
                _id: '$violationType',
                count: { $sum: 1 }
              }
            }
          ],
          byStatus: [
            {
              $group: {
                _id: '$status',
                count: { $sum: 1 }
              }
            }
          ],
          byLocation: [
            {
              $group: {
                _id: '$location',
                count: { $sum: 1 }
              }
            },
            { $sort: { count: -1 } },
            { $limit: 10 }
          ]
        }
      }
    ]);

    res.status(200).json({
      success: true,
      data: stats[0]
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error fetching statistics',
      error: error.message
    });
  }
};

module.exports = {
  getDashboardSummary,
  getStatsByDateRange
};
