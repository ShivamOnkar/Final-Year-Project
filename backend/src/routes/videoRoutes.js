const express = require('express');
const router = express.Router();
const multer = require('multer');
const path = require('path');
const fs = require('fs');
const {
  uploadVideo,
  processSource,
  getJobStatus,
  getAllJobs,
  cancelJob
} = require('../controllers/videoController');
const authMiddleware = require('../middleware/authMiddleware');
const roleMiddleware = require('../middleware/roleMiddleware');

// Ensure uploads directory exists
const uploadsDir = path.join(__dirname, '../../uploads/videos');
if (!fs.existsSync(uploadsDir)) {
  fs.mkdirSync(uploadsDir, { recursive: true });
}

// Configure multer for video uploads
const storage = multer.diskStorage({
  destination: (req, file, cb) => {
    cb(null, uploadsDir);
  },
  filename: (req, file, cb) => {
    const uniqueSuffix = Date.now() + '-' + Math.round(Math.random() * 1E9);
    cb(null, 'video-' + uniqueSuffix + path.extname(file.originalname));
  }
});

const fileFilter = (req, file, cb) => {
  // Accept video files only
  const allowedTypes = ['video/mp4', 'video/avi', 'video/mkv', 'video/mov', 'video/webm'];
  if (allowedTypes.includes(file.mimetype) || file.originalname.match(/\.(mp4|avi|mkv|mov|webm)$/i)) {
    cb(null, true);
  } else {
    cb(new Error('Only video files are allowed'), false);
  }
};

const upload = multer({
  storage,
  fileFilter,
  limits: {
    fileSize: 500 * 1024 * 1024 // 500MB limit
  }
});

// All routes require authentication
router.use(authMiddleware);

// @route   POST /api/video/upload
// @desc    Upload video for AI analysis
// @access  Private (Admin/Officer)
router.post('/upload', roleMiddleware(['ADMIN', 'OFFICER']), upload.single('video'), uploadVideo);

// @route   POST /api/video/process
// @desc    Trigger AI analysis on any video source (file path, RTSP URL, webcam index)
// @access  Private (Admin/Officer)
router.post('/process', roleMiddleware(['ADMIN', 'OFFICER']), processSource);

// @route   GET /api/video/jobs
// @desc    Get all processing jobs
// @access  Private
router.get('/jobs', getAllJobs);

// @route   GET /api/video/status/:jobId
// @desc    Get job status
// @access  Private
router.get('/status/:jobId', getJobStatus);

// @route   POST /api/video/cancel/:jobId
// @desc    Cancel a processing job
// @access  Private (Admin)
router.post('/cancel/:jobId', roleMiddleware(['ADMIN']), cancelJob);

module.exports = router;
