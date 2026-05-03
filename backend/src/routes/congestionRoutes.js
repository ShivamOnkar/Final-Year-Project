const express = require('express');
const router = express.Router();
const {
  getCongestionData,
  getCurrentCongestion,
  getCongestionStats
} = require('../controllers/congestionController');
const authMiddleware = require('../middleware/authMiddleware');

// All routes require authentication
router.use(authMiddleware);

// @route   GET /api/congestion/current
// @desc    Get latest congestion status per camera
// @access  Private (All roles)
router.get('/current', getCurrentCongestion);

// @route   GET /api/congestion/stats
// @desc    Get congestion statistics
// @access  Private (All roles)
router.get('/stats', getCongestionStats);

// @route   GET /api/congestion
// @desc    Get congestion data for cameras
// @access  Private (All roles)
router.get('/', getCongestionData);

module.exports = router;
