const mongoose = require('mongoose');

const cameraSchema = new mongoose.Schema({
  // Core fields (existing)
  cameraId: {
    type: String,
    required: [true, 'Camera ID is required'],
    unique: true,
    trim: true
  },
  location: {
    type: String,
    required: [true, 'Location is required'],
    trim: true
  },
  description: {
    type: String,
    trim: true
  },
  isActive: {
    type: Boolean,
    default: true
  },
  latitude: {
    type: Number
  },
  longitude: {
    type: Number
  },

  // NEW: Source configuration
  sourceType: {
    type: String,
    enum: ['MP4', 'RTSP', 'WEBCAM'],
    default: 'MP4'
  },
  sourcePath: {
    type: String
  },

  // NEW: Red light detection config
  stopLine: {
    p1: {
      x: Number,
      y: Number
    },
    p2: {
      x: Number,
      y: Number
    }
  },
  signalMode: {
    type: String,
    enum: ['MANUAL', 'AUTO'],
    default: 'MANUAL'
  },
  currentSignalState: {
    type: String,
    enum: ['RED', 'GREEN', 'YELLOW'],
    default: 'GREEN'
  },

  // NEW: Speed detection calibration
  calibration: {
    p1: {
      x: Number,
      y: Number
    },
    p2: {
      x: Number,
      y: Number
    },
    realDistanceMeters: Number
  },
  speedLimitKmph: {
    type: Number,
    default: 50
  },

  // NEW: Region of Interest for detection
  detectionROI: {
    x: Number,
    y: Number,
    width: Number,
    height: Number
  },

  // Timestamps
  createdAt: {
    type: Date,
    default: Date.now
  },
  updatedAt: {
    type: Date,
    default: Date.now
  }
});

// Update updatedAt on save
cameraSchema.pre('save', function(next) {
  this.updatedAt = Date.now();
  next();
});

module.exports = mongoose.model('Camera', cameraSchema);
