const mongoose = require('mongoose');

const fineRuleSchema = new mongoose.Schema({
  violationType: {
    type: String,
    required: [true, 'Violation type is required'],
    unique: true,
    enum: ['HELMET', 'TRIPLE_RIDE', 'RED_LIGHT', 'OVERSPEED', 'SPEEDING', 'WRONG_LANE', 'OTHER']
  },
  baseAmount: {
    type: Number,
    required: [true, 'Base amount is required'],
    min: 0
  },
  repeatMultiplier: {
    type: Number,
    default: 1.5,
    min: 1
  },
  description: {
    type: String,
    trim: true
  },
  notes: {
    type: String,
    trim: true
  },
  isActive: {
    type: Boolean,
    default: true
  },
  createdAt: {
    type: Date,
    default: Date.now
  }
});

module.exports = mongoose.model('FineRule', fineRuleSchema);
