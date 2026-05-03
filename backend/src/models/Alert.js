const mongoose = require('mongoose');

const alertSchema = new mongoose.Schema({
  type: {
    type: String,
    enum: ['VIOLATION', 'NEW_VIOLATION', 'REPEAT_OFFENDER', 'CONGESTION', 'CRITICAL_SPEED', 'SYSTEM'],
    required: [true, 'Alert type is required']
  },
  message: {
    type: String,
    required: [true, 'Alert message is required'],
    trim: true
  },
  severity: {
    type: String,
    enum: ['LOW', 'MEDIUM', 'HIGH', 'CRITICAL'],
    default: 'MEDIUM'
  },
  relatedViolationId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'Violation'
  },
  cameraId: {
    type: String
  },
  plateText: {
    type: String,
    uppercase: true
  },
  isRead: {
    type: Boolean,
    default: false
  },
  createdAt: {
    type: Date,
    default: Date.now
  }
});

// Index for efficient queries
alertSchema.index({ isRead: 1, createdAt: -1 });
alertSchema.index({ type: 1, createdAt: -1 });

module.exports = mongoose.model('Alert', alertSchema);
