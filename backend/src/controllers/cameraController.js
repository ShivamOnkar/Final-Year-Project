const Camera = require('../models/Camera');

/**
 * @desc    Get all cameras
 * @route   GET /api/cameras
 * @access  Private
 */
const getAllCameras = async (req, res) => {
  try {
    const { isActive } = req.query;
    const query = {};

    if (isActive !== undefined) {
      query.isActive = isActive === 'true';
    }

    const cameras = await Camera.find(query).sort({ createdAt: -1 });

    res.status(200).json({
      success: true,
      count: cameras.length,
      cameras
    });
  } catch (error) {
    console.error('Get cameras error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching cameras',
      error: error.message
    });
  }
};

/**
 * @desc    Get camera by ID
 * @route   GET /api/cameras/:id
 * @access  Private
 */
const getCameraById = async (req, res) => {
  try {
    const camera = await Camera.findOne({ cameraId: req.params.id });

    if (!camera) {
      return res.status(404).json({
        success: false,
        message: 'Camera not found'
      });
    }

    res.status(200).json({
      success: true,
      camera
    });
  } catch (error) {
    console.error('Get camera error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching camera',
      error: error.message
    });
  }
};

/**
 * @desc    Create new camera
 * @route   POST /api/cameras
 * @access  Private (Admin only)
 */
const createCamera = async (req, res) => {
  try {
    const {
      cameraId,
      location,
      description,
      sourceType,
      sourcePath,
      speedLimitKmph,
      signalMode,
      latitude,
      longitude
    } = req.body;

    // Check if camera ID already exists
    const existingCamera = await Camera.findOne({ cameraId });
    if (existingCamera) {
      return res.status(400).json({
        success: false,
        message: 'Camera with this ID already exists'
      });
    }

    const camera = await Camera.create({
      cameraId,
      location,
      description,
      sourceType: sourceType || 'MP4',
      sourcePath,
      speedLimitKmph: speedLimitKmph || 50,
      signalMode: signalMode || 'MANUAL',
      latitude,
      longitude
    });

    res.status(201).json({
      success: true,
      message: 'Camera created successfully',
      camera
    });
  } catch (error) {
    console.error('Create camera error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error creating camera',
      error: error.message
    });
  }
};

/**
 * @desc    Update camera
 * @route   PATCH /api/cameras/:id
 * @access  Private (Admin only)
 */
const updateCamera = async (req, res) => {
  try {
    const updateData = { ...req.body, updatedAt: new Date() };

    const camera = await Camera.findOneAndUpdate(
      { cameraId: req.params.id },
      updateData,
      { new: true, runValidators: true }
    );

    if (!camera) {
      return res.status(404).json({
        success: false,
        message: 'Camera not found'
      });
    }

    res.status(200).json({
      success: true,
      message: 'Camera updated successfully',
      camera
    });
  } catch (error) {
    console.error('Update camera error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error updating camera',
      error: error.message
    });
  }
};

/**
 * @desc    Update camera signal state
 * @route   PATCH /api/cameras/:id/signal
 * @access  Private (Admin/Officer)
 */
const updateSignalState = async (req, res) => {
  try {
    const { signalState } = req.body;

    if (!['RED', 'GREEN', 'YELLOW'].includes(signalState)) {
      return res.status(400).json({
        success: false,
        message: 'Invalid signal state. Must be RED, GREEN, or YELLOW'
      });
    }

    const camera = await Camera.findOneAndUpdate(
      { cameraId: req.params.id },
      { currentSignalState: signalState, updatedAt: new Date() },
      { new: true }
    );

    if (!camera) {
      return res.status(404).json({
        success: false,
        message: 'Camera not found'
      });
    }

    // Emit signal change event via Socket.IO
    const io = req.app.get('io');
    if (io) {
      io.emit('signal:change', {
        cameraId: req.params.id,
        signalState,
        timestamp: new Date()
      });
    }

    res.status(200).json({
      success: true,
      message: 'Signal state updated',
      camera
    });
  } catch (error) {
    console.error('Update signal error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error updating signal state',
      error: error.message
    });
  }
};

/**
 * @desc    Delete camera
 * @route   DELETE /api/cameras/:id
 * @access  Private (Admin only)
 */
const deleteCamera = async (req, res) => {
  try {
    const camera = await Camera.findOneAndDelete({ cameraId: req.params.id });

    if (!camera) {
      return res.status(404).json({
        success: false,
        message: 'Camera not found'
      });
    }

    res.status(200).json({
      success: true,
      message: 'Camera deleted successfully'
    });
  } catch (error) {
    console.error('Delete camera error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error deleting camera',
      error: error.message
    });
  }
};

module.exports = {
  getAllCameras,
  getCameraById,
  createCamera,
  updateCamera,
  updateSignalState,
  deleteCamera
};
