const express = require('express');
const router = express.Router();
const {
  getDashboardSummary,
  getStatsByDateRange
} = require('../controllers/dashboardController');
const authMiddleware = require('../middleware/authMiddleware');

// All dashboard routes require authentication
router.use(authMiddleware);

router.get('/summary', getDashboardSummary);
router.get('/stats', getStatsByDateRange);

module.exports = router;
