const Congestion = require('../models/Congestion');

/**
 * @desc    Get congestion data for cameras
 * @route   GET /api/congestion
 * @access  Private
 */
const getCongestionData = async (req, res) => {
  try {
    const { cameraId, hours = 24 } = req.query;
    const query = {};

    if (cameraId) {
      query.cameraId = cameraId;
    }

    // Get data from last N hours
    const hoursAgo = new Date();
    hoursAgo.setHours(hoursAgo.getHours() - parseInt(hours));
    query.windowStart = { $gte: hoursAgo };

    const congestionData = await Congestion.find(query)
      .sort({ windowStart: -1 })
      .limit(100);

    res.status(200).json({
      success: true,
      count: congestionData.length,
      data: congestionData
    });
  } catch (error) {
    console.error('Get congestion error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching congestion data',
      error: error.message
    });
  }
};

/**
 * @desc    Get latest congestion status per camera
 * @route   GET /api/congestion/current
 * @access  Private
 */
const getCurrentCongestion = async (req, res) => {
  try {
    // Get the most recent congestion record for each camera
    const currentCongestion = await Congestion.aggregate([
      {
        $sort: { windowStart: -1 }
      },
      {
        $group: {
          _id: '$cameraId',
          latestRecord: { $first: '$$ROOT' }
        }
      },
      {
        $replaceRoot: { newRoot: '$latestRecord' }
      }
    ]);

    res.status(200).json({
      success: true,
      data: currentCongestion
    });
  } catch (error) {
    console.error('Get current congestion error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching current congestion',
      error: error.message
    });
  }
};

/**
 * @desc    Get congestion statistics
 * @route   GET /api/congestion/stats
 * @access  Private
 */
const getCongestionStats = async (req, res) => {
  try {
    const { cameraId, days = 7 } = req.query;

    const daysAgo = new Date();
    daysAgo.setDate(daysAgo.getDate() - parseInt(days));

    const matchQuery = { windowStart: { $gte: daysAgo } };
    if (cameraId) {
      matchQuery.cameraId = cameraId;
    }

    const stats = await Congestion.aggregate([
      { $match: matchQuery },
      {
        $group: {
          _id: {
            cameraId: '$cameraId',
            level: '$level'
          },
          count: { $sum: 1 },
          avgVehicles: { $avg: '$vehicleCount' }
        }
      },
      {
        $group: {
          _id: '$_id.cameraId',
          levels: {
            $push: {
              level: '$_id.level',
              count: '$count',
              avgVehicles: '$avgVehicles'
            }
          }
        }
      }
    ]);

    res.status(200).json({
      success: true,
      stats
    });
  } catch (error) {
    console.error('Get congestion stats error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching congestion statistics',
      error: error.message
    });
  }
};

module.exports = {
  getCongestionData,
  getCurrentCongestion,
  getCongestionStats
};
