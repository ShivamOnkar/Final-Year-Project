const path = require('path');
const fs = require('fs');
const { v4: uuidv4 } = require('uuid');

// Store active processing jobs (mirrors AI service jobs)
const processingJobs = new Map();

// AI FastAPI service URL
const AI_SERVICE_URL = process.env.AI_SERVICE_URL || 'http://localhost:8010';

/**
 * Make HTTP request to AI service.
 */
const callAI = async (endpoint, body) => {
  const url = `${AI_SERVICE_URL}${endpoint}`;
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`AI service error (${response.status}): ${text}`);
  }
  return response.json();
};

// @desc    Upload video for AI analysis
// @route   POST /api/video/upload
// @access  Private (Admin/Officer)
const uploadVideo = async (req, res) => {
  try {
    if (!req.file) {
      return res.status(400).json({ message: 'No video file uploaded' });
    }

    const videoPath = path.resolve(req.file.path);
    const cameraId = req.body.cameraId || 'UPLOAD-' + uuidv4().slice(0, 8).toUpperCase();

    const io = req.app.get('io');

    console.log(`[Video Upload] File: ${videoPath}`);
    console.log(`[Video Upload] Camera: ${cameraId}`);
    console.log(`[Video Upload] Calling AI service at ${AI_SERVICE_URL}`);

    // Call AI FastAPI service to start processing
    let aiResponse;
    try {
      aiResponse = await callAI('/api/process-video', {
        source: videoPath,
        cameraId,
        noLoop: true,
      });
    } catch (err) {
      console.error(`[Video Upload] AI service call failed: ${err.message}`);
      return res.status(502).json({
        message: 'AI service unavailable. Make sure the AI server is running (cd ai-services && python3 app.py)',
        error: err.message,
      });
    }

    const jobId = aiResponse.jobId;
    console.log(`[Video Upload] AI job started: ${jobId}`);

    // Track job locally
    const job = {
      id: jobId,
      status: 'processing',
      videoPath,
      cameraId,
      originalName: req.file.originalname,
      startTime: new Date(),
      endTime: null,
      framesProcessed: 0,
      violationsFound: 0,
      error: null,
    };
    processingJobs.set(jobId, job);

    // Start polling AI service for status updates
    pollJobStatus(jobId, io);

    res.status(200).json({
      message: 'Video uploaded, AI analysis started',
      jobId,
      cameraId,
      filename: req.file.originalname,
    });
  } catch (error) {
    console.error('Video upload error:', error);
    res.status(500).json({ message: 'Failed to upload video', error: error.message });
  }
};

/**
 * Poll AI service for job status and emit Socket.IO updates.
 */
const pollJobStatus = async (jobId, io) => {
  const job = processingJobs.get(jobId);
  if (!job) return;

  const pollInterval = setInterval(async () => {
    try {
      const url = `${AI_SERVICE_URL}/api/job/${jobId}`;
      const response = await fetch(url);
      if (!response.ok) {
        clearInterval(pollInterval);
        return;
      }

      const status = await response.json();
      job.framesProcessed = status.framesProcessed;
      job.violationsFound = status.violationsFound;
      job.status = status.status;
      job.error = status.error;

      // Emit progress
      io.emit('video:progress', {
        jobId,
        framesProcessed: status.framesProcessed,
        violationsFound: status.violationsFound,
        status: status.status,
      });

      // Stop polling when done
      if (status.status === 'completed' || status.status === 'failed') {
        job.endTime = new Date();
        clearInterval(pollInterval);

        io.emit('video:status', {
          jobId,
          status: status.status,
          message: status.status === 'completed'
            ? `Analysis complete — ${status.violationsFound} violations found`
            : `Failed: ${status.error}`,
          framesProcessed: status.framesProcessed,
          violationsFound: status.violationsFound,
          duration: job.endTime ? (job.endTime - job.startTime) / 1000 : null,
        });

        console.log(`[Video] Job ${jobId.slice(0, 8)} ${status.status} — ${status.framesProcessed} frames, ${status.violationsFound} violations`);
      }
    } catch (err) {
      // AI service might be temporarily busy, keep polling
    }
  }, 2000); // Poll every 2 seconds
};

/**
 * @desc    Trigger AI analysis on any video source (file path, RTSP URL, webcam)
 * @route   POST /api/video/process
 * @access  Private (Admin/Officer)
 */
const processSource = async (req, res) => {
  try {
    const { source, cameraId } = req.body;

    if (!source) {
      return res.status(400).json({ message: 'source is required' });
    }

    const resolvedCameraId = cameraId || 'LIVE-' + uuidv4().slice(0, 8).toUpperCase();
    const io = req.app.get('io');
    const isStream = source.startsWith('rtsp://') || /^\d+$/.test(source);

    let aiResponse;
    try {
      aiResponse = await callAI('/api/process-video', {
        source,
        cameraId: resolvedCameraId,
        noLoop: !isStream,
      });
    } catch (err) {
      return res.status(502).json({
        message: 'AI service unavailable',
        error: err.message,
      });
    }

    const jobId = aiResponse.jobId;
    const job = {
      id: jobId,
      status: 'processing',
      videoPath: source,
      cameraId: resolvedCameraId,
      originalName: path.basename(source),
      startTime: new Date(),
      endTime: null,
      framesProcessed: 0,
      violationsFound: 0,
      error: null,
    };
    processingJobs.set(jobId, job);
    pollJobStatus(jobId, io);

    res.status(200).json({
      message: 'AI processing started',
      jobId,
      cameraId: resolvedCameraId,
      source,
      mode: isStream ? 'live' : 'batch',
    });
  } catch (error) {
    console.error('Process source error:', error);
    res.status(500).json({ message: 'Failed to start processing', error: error.message });
  }
};

// @desc    Get job status
// @route   GET /api/video/status/:jobId
const getJobStatus = async (req, res) => {
  const { jobId } = req.params;
  const job = processingJobs.get(jobId);

  if (!job) {
    return res.status(404).json({ message: 'Job not found' });
  }

  res.json({
    id: job.id,
    status: job.status,
    cameraId: job.cameraId,
    originalName: job.originalName,
    framesProcessed: job.framesProcessed,
    violationsFound: job.violationsFound,
    startTime: job.startTime,
    endTime: job.endTime,
    duration: job.endTime ? (job.endTime - job.startTime) / 1000 : null,
    error: job.error,
  });
};

// @desc    Get all jobs
// @route   GET /api/video/jobs
const getAllJobs = async (req, res) => {
  const jobs = Array.from(processingJobs.values()).map(job => ({
    id: job.id,
    status: job.status,
    cameraId: job.cameraId,
    originalName: job.originalName,
    framesProcessed: job.framesProcessed,
    violationsFound: job.violationsFound,
    startTime: job.startTime,
    endTime: job.endTime,
    error: job.error,
  }));
  res.json({ jobs });
};

// @desc    Cancel a processing job
// @route   POST /api/video/cancel/:jobId
const cancelJob = async (req, res) => {
  const { jobId } = req.params;
  const job = processingJobs.get(jobId);

  if (!job) {
    return res.status(404).json({ message: 'Job not found' });
  }

  if (job.status !== 'processing') {
    return res.status(400).json({ message: 'Job is not currently processing' });
  }

  job.status = 'cancelled';
  job.endTime = new Date();

  const io = req.app.get('io');
  io.emit('video:status', { jobId, status: 'cancelled', message: 'Job cancelled by user' });

  res.json({ message: 'Job cancelled', jobId });
};

module.exports = {
  uploadVideo,
  processSource,
  getJobStatus,
  getAllJobs,
  cancelJob,
};
