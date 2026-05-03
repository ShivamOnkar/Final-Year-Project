const express = require('express');
const router = express.Router();
const { ingestAIViolation, ingestCongestion } = require('../controllers/aiViolationController');
const aiKeyMiddleware = require('../middleware/aiKeyMiddleware');

// All AI routes are protected by X-AI-KEY header
router.use(aiKeyMiddleware);

// @route   POST /api/ai/violations
// @desc    Ingest AI-detected violation
// @access  AI Services only
router.post('/violations', ingestAIViolation);

// @route   POST /api/ai/congestion
// @desc    Ingest congestion data from AI
// @access  AI Services only
router.post('/congestion', ingestCongestion);

module.exports = router;
