const Violation = require('../models/Violation');
const Challan = require('../models/Challan');
const FineRule = require('../models/FineRule');
const Alert = require('../models/Alert');
const { v4: uuidv4 } = require('uuid');
const fs = require('fs');
const path = require('path');

/**
 * Helper to decode base64 and save image to disk
 */
const saveBase64Image = (base64Data, subfolder = 'violations') => {
  const uploadDir = path.join(__dirname, `../../uploads/${subfolder}`);

  // Create directory if it doesn't exist
  if (!fs.existsSync(uploadDir)) {
    fs.mkdirSync(uploadDir, { recursive: true });
  }

  const filename = `${uuidv4()}.jpg`;
  const filepath = path.join(uploadDir, filename);

  // Remove data:image/jpeg;base64, prefix if present
  const base64Clean = base64Data.replace(/^data:image\/\w+;base64,/, '');
  const buffer = Buffer.from(base64Clean, 'base64');

  fs.writeFileSync(filepath, buffer);
  return `/uploads/${subfolder}/${filename}`;
};

/**
 * Helper function to generate challan for a violation
 */
const generateChallan = async (violation) => {
  try {
    // Find the fine rule for this violation type
    const fineRule = await FineRule.findOne({
      violationType: violation.violationType,
      isActive: true
    });

    if (!fineRule) {
      console.log(`No fine rule found for violation type: ${violation.violationType}`);
      return null;
    }

    // Count repeat offenses in last 30 days for this plate
    const thirtyDaysAgo = new Date();
    thirtyDaysAgo.setDate(thirtyDaysAgo.getDate() - 30);

    const repeatCount = await Violation.countDocuments({
      licensePlate: violation.licensePlate,
      timestamp: { $gte: thirtyDaysAgo },
      _id: { $ne: violation._id }
    });

    // Calculate amount with repeat multiplier
    const amount = fineRule.baseAmount * Math.pow(fineRule.repeatMultiplier, repeatCount);

    // Generate unique challan ID
    const challanId = `CH-${Date.now()}-${Math.random().toString(36).substr(2, 9).toUpperCase()}`;

    const challan = await Challan.create({
      challanId,
      violationId: violation._id,
      plateText: violation.licensePlate,
      amount: Math.round(amount),
      repeatCount,
      status: 'UNPAID'
    });

    console.log(`Challan generated: ${challanId} for Rs. ${Math.round(amount)}`);
    return challan;
  } catch (error) {
    console.error('Challan generation error:', error);
    return null;
  }
};

/**
 * Helper function to check for repeat offenders and create alerts
 */
const checkRepeatOffender = async (violation, io) => {
  try {
    if (!violation.licensePlate || violation.licensePlate === 'UNKNOWN') {
      return;
    }

    const sevenDaysAgo = new Date();
    sevenDaysAgo.setDate(sevenDaysAgo.getDate() - 7);

    const recentViolations = await Violation.countDocuments({
      licensePlate: violation.licensePlate,
      timestamp: { $gte: sevenDaysAgo }
    });

    // If more than 3 violations in 7 days, create alert
    if (recentViolations >= 3) {
      const alert = await Alert.create({
        type: 'REPEAT_OFFENDER',
        message: `Repeat offender detected: ${violation.licensePlate} has ${recentViolations} violations in the last 7 days`,
        severity: recentViolations >= 5 ? 'CRITICAL' : 'HIGH',
        relatedViolationId: violation._id,
        plateText: violation.licensePlate,
        cameraId: violation.cameraId
      });

      // Emit alert via Socket.IO
      if (io) {
        io.emit('alert:new', {
          _id: alert._id,
          type: alert.type,
          message: alert.message,
          severity: alert.severity,
          plateText: alert.plateText,
          createdAt: alert.createdAt
        });
      }
    }
  } catch (error) {
    console.error('Repeat offender check error:', error);
  }
};

/**
 * @desc    Ingest AI-detected violation
 * @route   POST /api/ai/violations
 * @access  AI Services (X-AI-KEY header)
 */
const ingestAIViolation = async (req, res) => {
  try {
    const {
      cameraId,
      timestamp,
      violationType,
      plateText,
      confidence,
      meta,
      proofImageBase64,
      plateCropBase64,
      trackId
    } = req.body;

    // Validation
    if (!cameraId || !violationType) {
      return res.status(400).json({
        success: false,
        message: 'cameraId and violationType are required'
      });
    }

    // Validate violation type
    const validTypes = ['HELMET', 'TRIPLE_RIDE', 'RED_LIGHT', 'OVERSPEED', 'SPEEDING', 'WRONG_LANE', 'OTHER'];
    if (!validTypes.includes(violationType)) {
      return res.status(400).json({
        success: false,
        message: `Invalid violationType. Must be one of: ${validTypes.join(', ')}`
      });
    }

    // Save proof image if provided
    let imagePath = null;
    if (proofImageBase64) {
      try {
        imagePath = saveBase64Image(proofImageBase64, 'violations');
      } catch (err) {
        console.error('Error saving proof image:', err);
      }
    }

    // Save plate crop if provided
    let plateCropPath = null;
    if (plateCropBase64) {
      try {
        plateCropPath = saveBase64Image(plateCropBase64, 'plates');
      } catch (err) {
        console.error('Error saving plate crop:', err);
      }
    }

    // Create violation record
    const violation = await Violation.create({
      licensePlate: plateText || 'UNKNOWN',
      violationType,
      location: `Camera: ${cameraId}`,
      timestamp: timestamp ? new Date(timestamp) : new Date(),
      imagePath,
      plateCropPath,
      cameraId,
      trackId,
      confidence,
      source: 'AI',
      meta: meta || {},
      status: 'PENDING'
    });

    // Get Socket.IO instance and emit real-time event
    const io = req.app.get('io');
    if (io) {
      io.emit('violation:new', {
        _id: violation._id,
        licensePlate: violation.licensePlate,
        violationType: violation.violationType,
        cameraId: violation.cameraId,
        timestamp: violation.timestamp,
        confidence: violation.confidence,
        imagePath: violation.imagePath,
        source: 'AI'
      });
    }

    // Generate challan automatically if plate is known
    let challan = null;
    if (plateText && plateText !== 'UNKNOWN') {
      challan = await generateChallan(violation);

      // Check for repeat offender
      await checkRepeatOffender(violation, io);
    }

    // Create an alert for every new AI-detected violation
    try {
      const alert = await Alert.create({
        type: 'NEW_VIOLATION',
        message: `New ${violationType} violation detected at camera ${cameraId}`,
        severity: 'MEDIUM',
        relatedViolationId: violation._id,
        plateText: plateText || 'UNKNOWN',
        cameraId
      });

      if (io) {
        io.emit('alert:new', {
          _id: alert._id,
          type: alert.type,
          message: alert.message,
          severity: alert.severity,
          plateText: alert.plateText,
          cameraId: alert.cameraId,
          createdAt: alert.createdAt
        });
      }
    } catch (alertError) {
      console.error('Alert creation error:', alertError);
    }

    res.status(201).json({
      success: true,
      message: 'AI violation ingested successfully',
      data: {
        violationId: violation._id,
        challanId: challan ? challan.challanId : null
      }
    });

  } catch (error) {
    console.error('AI violation ingestion error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error ingesting AI violation',
      error: error.message
    });
  }
};

/**
 * @desc    Ingest congestion data from AI
 * @route   POST /api/ai/congestion
 * @access  AI Services (X-AI-KEY header)
 */
const ingestCongestion = async (req, res) => {
  try {
    const Congestion = require('../models/Congestion');
    const { cameraId, windowStart, windowEnd, vehicleCount, level } = req.body;

    if (!cameraId || !vehicleCount || !level) {
      return res.status(400).json({
        success: false,
        message: 'cameraId, vehicleCount, and level are required'
      });
    }

    const congestion = await Congestion.create({
      cameraId,
      windowStart: windowStart ? new Date(windowStart) : new Date(Date.now() - 60000),
      windowEnd: windowEnd ? new Date(windowEnd) : new Date(),
      vehicleCount,
      level
    });

    // Emit via Socket.IO
    const io = req.app.get('io');
    if (io) {
      io.emit('congestion:update', {
        cameraId: congestion.cameraId,
        vehicleCount: congestion.vehicleCount,
        level: congestion.level,
        timestamp: congestion.createdAt
      });

      // Create alert if congestion is HIGH
      if (level === 'HIGH') {
        const alert = await Alert.create({
          type: 'CONGESTION',
          message: `High congestion detected at camera ${cameraId}: ${vehicleCount} vehicles`,
          severity: 'HIGH',
          cameraId
        });
        io.emit('alert:new', alert);
      }
    }

    res.status(201).json({
      success: true,
      message: 'Congestion data ingested',
      data: congestion
    });

  } catch (error) {
    console.error('Congestion ingestion error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error ingesting congestion data',
      error: error.message
    });
  }
};

module.exports = {
  ingestAIViolation,
  ingestCongestion
};
