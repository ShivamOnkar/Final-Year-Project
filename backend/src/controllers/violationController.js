const Violation = require('../models/Violation');
const path = require('path');

// @desc    Get all violations with filters
// @route   GET /api/violations
// @access  Private
const getAllViolations = async (req, res) => {
  try {
    const { violationType, dateFrom, dateTo, licensePlate, status, page = 1, limit = 10 } = req.query;

    // Build query
    const query = {};

    if (violationType) {
      query.violationType = violationType;
    }

    if (licensePlate) {
      query.licensePlate = { $regex: licensePlate, $options: 'i' };
    }

    if (status) {
      query.status = status;
    }

    if (dateFrom || dateTo) {
      query.timestamp = {};
      if (dateFrom) {
        query.timestamp.$gte = new Date(dateFrom);
      }
      if (dateTo) {
        query.timestamp.$lte = new Date(dateTo);
      }
    }

    // Pagination
    const skip = (parseInt(page) - 1) * parseInt(limit);
    const total = await Violation.countDocuments(query);

    const violations = await Violation.find(query)
      .populate('createdBy', 'name email role')
      .sort({ timestamp: -1 })
      .skip(skip)
      .limit(parseInt(limit));

    res.status(200).json({
      success: true,
      count: violations.length,
      total,
      page: parseInt(page),
      pages: Math.ceil(total / parseInt(limit)),
      violations
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error fetching violations',
      error: error.message
    });
  }
};

// @desc    Get single violation
// @route   GET /api/violations/:id
// @access  Private
const getViolationById = async (req, res) => {
  try {
    const violation = await Violation.findById(req.params.id)
      .populate('createdBy', 'name email role');

    if (!violation) {
      return res.status(404).json({
        success: false,
        message: 'Violation not found'
      });
    }

    res.status(200).json({
      success: true,
      violation
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error fetching violation',
      error: error.message
    });
  }
};

// @desc    Create new violation
// @route   POST /api/violations
// @access  Private (Admin, Officer)
const createViolation = async (req, res) => {
  try {
    const { licensePlate, violationType, location, timestamp, notes, status } = req.body;

    // Validation
    if (!licensePlate || !violationType || !location) {
      return res.status(400).json({
        success: false,
        message: 'Please provide licensePlate, violationType, and location'
      });
    }

    // Handle image upload
    let imagePath = null;
    if (req.file) {
      imagePath = `/uploads/violations/${req.file.filename}`;
    }

    // Create violation
    const violation = await Violation.create({
      licensePlate,
      violationType,
      location,
      timestamp: timestamp || Date.now(),
      imagePath,
      createdBy: req.user.id,
      notes,
      status: status || 'PENDING'
    });

    // Populate createdBy
    await violation.populate('createdBy', 'name email role');

    res.status(201).json({
      success: true,
      message: 'Violation created successfully',
      violation
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error creating violation',
      error: error.message
    });
  }
};

// @desc    Update violation
// @route   PATCH /api/violations/:id
// @access  Private (Admin, Officer)
const updateViolation = async (req, res) => {
  try {
    const { status, notes, licensePlate, violationType, location } = req.body;

    const violation = await Violation.findById(req.params.id);

    if (!violation) {
      return res.status(404).json({
        success: false,
        message: 'Violation not found'
      });
    }

    // Update fields
    if (status) violation.status = status;
    if (notes !== undefined) violation.notes = notes;
    if (licensePlate) violation.licensePlate = licensePlate;
    if (violationType) violation.violationType = violationType;
    if (location) violation.location = location;

    await violation.save();
    await violation.populate('createdBy', 'name email role');

    res.status(200).json({
      success: true,
      message: 'Violation updated successfully',
      violation
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error updating violation',
      error: error.message
    });
  }
};

// @desc    Delete violation
// @route   DELETE /api/violations/:id
// @access  Private (Admin only)
const deleteViolation = async (req, res) => {
  try {
    const violation = await Violation.findById(req.params.id);

    if (!violation) {
      return res.status(404).json({
        success: false,
        message: 'Violation not found'
      });
    }

    await Violation.findByIdAndDelete(req.params.id);

    res.status(200).json({
      success: true,
      message: 'Violation deleted successfully'
    });
  } catch (error) {
    res.status(500).json({
      success: false,
      message: 'Server error deleting violation',
      error: error.message
    });
  }
};

module.exports = {
  getAllViolations,
  getViolationById,
  createViolation,
  updateViolation,
  deleteViolation
};
