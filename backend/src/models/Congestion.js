const mongoose = require('mongoose');

const congestionSchema = new mongoose.Schema({
  cameraId: {
    type: String,
    required: [true, 'Camera ID is required'],
    index: true
  },
  windowStart: {
    type: Date,
    required: [true, 'Window start is required']
  },
  windowEnd: {
    type: Date,
    required: [true, 'Window end is required']
  },
  vehicleCount: {
    type: Number,
    required: [true, 'Vehicle count is required'],
    min: 0
  },
  level: {
    type: String,
    enum: ['LOW', 'MEDIUM', 'HIGH'],
    required: [true, 'Congestion level is required']
  },
  createdAt: {
    type: Date,
    default: Date.now
  }
});

// Index for efficient time-based queries
congestionSchema.index({ cameraId: 1, windowStart: -1 });

module.exports = mongoose.model('Congestion', congestionSchema);
