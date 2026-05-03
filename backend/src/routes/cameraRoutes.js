const express = require('express');
const router = express.Router();
const {
  getAllCameras,
  getCameraById,
  createCamera,
  updateCamera,
  updateSignalState,
  deleteCamera
} = require('../controllers/cameraController');
const authMiddleware = require('../middleware/authMiddleware');
const roleMiddleware = require('../middleware/roleMiddleware');
const aiKeyMiddleware = require('../middleware/aiKeyMiddleware');

// Middleware that allows either JWT auth or AI key auth
const flexibleAuth = (req, res, next) => {
  // Check if AI key is present
  if (req.headers['x-ai-key']) {
    return aiKeyMiddleware(req, res, next);
  }
  // Otherwise use JWT auth
  return authMiddleware(req, res, next);
};

// @route   GET /api/cameras
// @desc    Get all cameras
// @access  Private (All roles) or AI Key
router.get('/', flexibleAuth, getAllCameras);

// @route   GET /api/cameras/:id
// @desc    Get camera by ID
// @access  Private (All roles) or AI Key
router.get('/:id', flexibleAuth, getCameraById);

// @route   POST /api/cameras
// @desc    Create new camera
// @access  Private (Admin only)
router.post('/', authMiddleware, roleMiddleware(['ADMIN']), createCamera);

// @route   PATCH /api/cameras/:id
// @desc    Update camera
// @access  Private (Admin only)
router.patch('/:id', authMiddleware, roleMiddleware(['ADMIN']), updateCamera);

// @route   PATCH /api/cameras/:id/signal
// @desc    Update camera signal state
// @access  Private (Admin/Officer)
router.patch('/:id/signal', authMiddleware, roleMiddleware(['ADMIN', 'OFFICER']), updateSignalState);

// @route   DELETE /api/cameras/:id
// @desc    Delete camera
// @access  Private (Admin only)
router.delete('/:id', authMiddleware, roleMiddleware(['ADMIN']), deleteCamera);

module.exports = router;
