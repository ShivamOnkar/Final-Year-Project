const express = require('express');
const router = express.Router();
const {
  getAllViolations,
  getViolationById,
  createViolation,
  updateViolation,
  deleteViolation
} = require('../controllers/violationController');
const authMiddleware = require('../middleware/authMiddleware');
const roleMiddleware = require('../middleware/roleMiddleware');
const upload = require('../middleware/uploadMiddleware');

// All routes require authentication
router.use(authMiddleware);

// Get all violations - accessible to all authenticated users
router.get('/', getAllViolations);

// Get single violation - accessible to all authenticated users
router.get('/:id', getViolationById);

// Create violation - Admin and Officer only
router.post(
  '/',
  roleMiddleware(['ADMIN', 'OFFICER']),
  upload.single('image'),
  createViolation
);

// Update violation - Admin and Officer only
router.patch(
  '/:id',
  roleMiddleware(['ADMIN', 'OFFICER']),
  updateViolation
);

// Delete violation - Admin only
router.delete(
  '/:id',
  roleMiddleware(['ADMIN']),
  deleteViolation
);

module.exports = router;
