const express = require('express');
const router = express.Router();
const {
  getAllAlerts,
  getUnreadCount,
  markAsRead,
  markAllAsRead,
  cleanupOldAlerts
} = require('../controllers/alertController');
const authMiddleware = require('../middleware/authMiddleware');
const roleMiddleware = require('../middleware/roleMiddleware');

// All routes require authentication
router.use(authMiddleware);

// @route   GET /api/alerts/unread-count
// @desc    Get unread alerts count
// @access  Private (All roles)
router.get('/unread-count', getUnreadCount);

// @route   PATCH /api/alerts/mark-all-read
// @desc    Mark all alerts as read
// @access  Private (All roles)
router.patch('/mark-all-read', markAllAsRead);

// @route   DELETE /api/alerts/cleanup
// @desc    Delete old alerts (cleanup)
// @access  Private (Admin only)
router.delete('/cleanup', roleMiddleware(['ADMIN']), cleanupOldAlerts);

// @route   GET /api/alerts
// @desc    Get all alerts
// @access  Private (All roles)
router.get('/', getAllAlerts);

// @route   PATCH /api/alerts/:id/read
// @desc    Mark alert as read
// @access  Private (All roles)
router.patch('/:id/read', markAsRead);

module.exports = router;
