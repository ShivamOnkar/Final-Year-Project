const express = require('express');
const cors = require('cors');
const morgan = require('morgan');
const path = require('path');

const app = express();

// Middleware
app.use(cors());
app.use(express.json({ limit: '50mb' })); // Increased for base64 images
app.use(express.urlencoded({ extended: true, limit: '50mb' }));
app.use(morgan('dev'));

// Static files for uploaded images
app.use('/uploads', express.static(path.join(__dirname, '../uploads')));

// ============================================
// API Routes
// ============================================

// Auth routes
app.use('/api/auth', require('./routes/authRoutes'));

// User management routes
app.use('/api/users', require('./routes/userRoutes'));

// Violation routes
app.use('/api/violations', require('./routes/violationRoutes'));

// Dashboard routes
app.use('/api/dashboard', require('./routes/dashboardRoutes'));

// NEW Phase-2 Routes
// AI ingestion routes (for AI microservices)
app.use('/api/ai', require('./routes/aiRoutes'));

// Camera management routes
app.use('/api/cameras', require('./routes/cameraRoutes'));

// Challan/Fine management routes
app.use('/api/challans', require('./routes/challanRoutes'));

// Congestion data routes
app.use('/api/congestion', require('./routes/congestionRoutes'));

// Alert routes
app.use('/api/alerts', require('./routes/alertRoutes'));

// Video upload and processing routes
app.use('/api/video', require('./routes/videoRoutes'));

// ============================================
// Health & Info Routes
// ============================================

// Health check route
app.get('/health', (req, res) => {
  res.status(200).json({
    success: true,
    message: 'Server is running',
    timestamp: new Date().toISOString(),
    socketIO: !!req.app.get('io')
  });
});

// Root route
app.get('/', (req, res) => {
  res.status(200).json({
    success: true,
    message: 'Hybrid Traffic Safety Management System API',
    version: '2.0.0',
    phase: 'Phase-2 (AI Integration)',
    endpoints: {
      auth: '/api/auth',
      users: '/api/users',
      violations: '/api/violations',
      dashboard: '/api/dashboard',
      ai: '/api/ai',
      cameras: '/api/cameras',
      challans: '/api/challans',
      congestion: '/api/congestion',
      alerts: '/api/alerts'
    }
  });
});

// ============================================
// Error Handling
// ============================================

// 404 handler
app.use((req, res) => {
  res.status(404).json({
    success: false,
    message: 'Route not found'
  });
});

// Error handler
app.use((err, req, res, next) => {
  console.error(err.stack);

  // Multer error handling
  if (err.name === 'MulterError') {
    if (err.code === 'LIMIT_FILE_SIZE') {
      return res.status(400).json({
        success: false,
        message: 'File too large. Maximum size is 500MB for videos.'
      });
    }
    return res.status(400).json({
      success: false,
      message: err.message
    });
  }

  // Mongoose validation error
  if (err.name === 'ValidationError') {
    const messages = Object.values(err.errors).map(e => e.message);
    return res.status(400).json({
      success: false,
      message: messages.join(', ')
    });
  }

  // Mongoose duplicate key error
  if (err.code === 11000) {
    const field = Object.keys(err.keyPattern)[0];
    return res.status(400).json({
      success: false,
      message: `Duplicate value for field: ${field}`
    });
  }

  res.status(err.status || 500).json({
    success: false,
    message: err.message || 'Internal server error'
  });
});

module.exports = app;
