const express = require('express');
const router = express.Router();
const { login, register, getMe } = require('../controllers/authController');
const authMiddleware = require('../middleware/authMiddleware');

// Public routes
router.post('/login', login);
router.post('/register', register); // Should be protected by Admin role in production

// Protected routes
router.get('/me', authMiddleware, getMe);

module.exports = router;
