const express = require('express');
const router = express.Router();
const {
  getAllChallans,
  getChallanById,
  updateChallanStatus,
  getChallanStats
} = require('../controllers/challanController');
const authMiddleware = require('../middleware/authMiddleware');
const roleMiddleware = require('../middleware/roleMiddleware');

// All routes require authentication
router.use(authMiddleware);

// @route   GET /api/challans/stats
// @desc    Get challan statistics
// @access  Private (All roles)
router.get('/stats', getChallanStats);

// @route   GET /api/challans
// @desc    Get all challans with filters
// @access  Private (All roles)
router.get('/', getAllChallans);

// @route   GET /api/challans/:id
// @desc    Get challan by ID
// @access  Private (All roles)
router.get('/:id', getChallanById);

// @route   PATCH /api/challans/:id
// @desc    Update challan status
// @access  Private (Admin/Officer)
router.patch('/:id', roleMiddleware(['ADMIN', 'OFFICER']), updateChallanStatus);

module.exports = router;
