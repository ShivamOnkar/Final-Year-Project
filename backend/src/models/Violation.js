const mongoose = require('mongoose');

const violationSchema = new mongoose.Schema({
  // Core fields (existing)
  licensePlate: {
    type: String,
    uppercase: true,
    trim: true,
    default: 'UNKNOWN'
  },
  violationType: {
    type: String,
    required: [true, 'Violation type is required'],
    enum: ['HELMET', 'TRIPLE_RIDE', 'RED_LIGHT', 'OVERSPEED', 'SPEEDING', 'WRONG_LANE', 'OTHER']
  },
  location: {
    type: String,
    trim: true
  },
  timestamp: {
    type: Date,
    required: [true, 'Timestamp is required'],
    default: Date.now
  },
  imagePath: {
    type: String,
    default: null
  },
  createdBy: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'User'
  },
  status: {
    type: String,
    enum: ['PENDING', 'REVIEWED', 'FINED', 'DISMISSED'],
    default: 'PENDING'
  },
  notes: {
    type: String,
    trim: true
  },

  // NEW: AI-related fields
  cameraId: {
    type: String,
    index: true
  },
  trackId: {
    type: String
  },
  confidence: {
    type: Number,
    min: 0,
    max: 1
  },
  source: {
    type: String,
    enum: ['MANUAL', 'AI'],
    default: 'MANUAL'
  },
  meta: {
    riderCount: Number,
    speedKmph: Number,
    speedLimitKmph: Number,
    signalState: {
      type: String,
      enum: ['RED', 'GREEN', 'YELLOW']
    },
    ocrConfidence: Number
  },
  plateCropPath: {
    type: String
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

// Compound index for deduplication queries
violationSchema.index({ cameraId: 1, licensePlate: 1, violationType: 1, timestamp: 1 });

// Update updatedAt on save
violationSchema.pre('save', function(next) {
  this.updatedAt = Date.now();
  next();
});

module.exports = mongoose.model('Violation', violationSchema);
