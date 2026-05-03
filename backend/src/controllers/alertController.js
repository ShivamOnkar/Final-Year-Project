const Alert = require('../models/Alert');

/**
 * @desc    Get all alerts
 * @route   GET /api/alerts
 * @access  Private
 */
const getAllAlerts = async (req, res) => {
  try {
    const { type, isRead, page = 1, limit = 20 } = req.query;
    const query = {};

    if (type) {
      query.type = type;
    }

    if (isRead !== undefined) {
      query.isRead = isRead === 'true';
    }

    const skip = (parseInt(page) - 1) * parseInt(limit);
    const total = await Alert.countDocuments(query);

    const alerts = await Alert.find(query)
      .populate({
        path: 'relatedViolationId',
        select: 'violationType licensePlate cameraId'
      })
      .sort({ createdAt: -1 })
      .skip(skip)
      .limit(parseInt(limit));

    res.status(200).json({
      success: true,
      alerts,
      pagination: {
        total,
        page: parseInt(page),
        pages: Math.ceil(total / parseInt(limit)),
        limit: parseInt(limit)
      }
    });
  } catch (error) {
    console.error('Get alerts error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching alerts',
      error: error.message
    });
  }
};

/**
 * @desc    Get unread alerts count
 * @route   GET /api/alerts/unread-count
 * @access  Private
 */
const getUnreadCount = async (req, res) => {
  try {
    const count = await Alert.countDocuments({ isRead: false });

    res.status(200).json({
      success: true,
      unreadCount: count
    });
  } catch (error) {
    console.error('Get unread count error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching unread count',
      error: error.message
    });
  }
};

/**
 * @desc    Mark alert as read
 * @route   PATCH /api/alerts/:id/read
 * @access  Private
 */
const markAsRead = async (req, res) => {
  try {
    const alert = await Alert.findByIdAndUpdate(
      req.params.id,
      { isRead: true },
      { new: true }
    );

    if (!alert) {
      return res.status(404).json({
        success: false,
        message: 'Alert not found'
      });
    }

    res.status(200).json({
      success: true,
      message: 'Alert marked as read',
      alert
    });
  } catch (error) {
    console.error('Mark as read error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error marking alert as read',
      error: error.message
    });
  }
};

/**
 * @desc    Mark all alerts as read
 * @route   PATCH /api/alerts/mark-all-read
 * @access  Private
 */
const markAllAsRead = async (req, res) => {
  try {
    const result = await Alert.updateMany(
      { isRead: false },
      { isRead: true }
    );

    res.status(200).json({
      success: true,
      message: `${result.modifiedCount} alerts marked as read`
    });
  } catch (error) {
    console.error('Mark all as read error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error marking alerts as read',
      error: error.message
    });
  }
};

/**
 * @desc    Delete old alerts (cleanup)
 * @route   DELETE /api/alerts/cleanup
 * @access  Private (Admin only)
 */
const cleanupOldAlerts = async (req, res) => {
  try {
    const { days = 30 } = req.query;

    const cutoffDate = new Date();
    cutoffDate.setDate(cutoffDate.getDate() - parseInt(days));

    const result = await Alert.deleteMany({
      createdAt: { $lt: cutoffDate },
      isRead: true
    });

    res.status(200).json({
      success: true,
      message: `${result.deletedCount} old alerts deleted`
    });
  } catch (error) {
    console.error('Cleanup alerts error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error cleaning up alerts',
      error: error.message
    });
  }
};

module.exports = {
  getAllAlerts,
  getUnreadCount,
  markAsRead,
  markAllAsRead,
  cleanupOldAlerts
};
