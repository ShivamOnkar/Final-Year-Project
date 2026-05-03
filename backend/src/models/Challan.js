const mongoose = require('mongoose');

const challanSchema = new mongoose.Schema({
  challanId: {
    type: String,
    required: [true, 'Challan ID is required'],
    unique: true
  },
  violationId: {
    type: mongoose.Schema.Types.ObjectId,
    ref: 'Violation',
    required: [true, 'Violation ID is required']
  },
  plateText: {
    type: String,
    uppercase: true,
    trim: true
  },
  amount: {
    type: Number,
    required: [true, 'Amount is required'],
    min: 0
  },
  status: {
    type: String,
    enum: ['UNPAID', 'PAID', 'CANCELLED'],
    default: 'UNPAID'
  },
  repeatCount: {
    type: Number,
    default: 0
  },
  generatedAt: {
    type: Date,
    default: Date.now
  },
  paidAt: {
    type: Date
  },
  pdfPath: {
    type: String
  }
});

// Indexes for efficient queries
challanSchema.index({ plateText: 1, status: 1 });
challanSchema.index({ challanId: 1 });
challanSchema.index({ generatedAt: -1 });

module.exports = mongoose.model('Challan', challanSchema);
