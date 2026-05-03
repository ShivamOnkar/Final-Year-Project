const Challan = require('../models/Challan');

/**
 * @desc    Get all challans with filters
 * @route   GET /api/challans
 * @access  Private
 */
const getAllChallans = async (req, res) => {
  try {
    const { status, plateText, page = 1, limit = 10 } = req.query;
    const query = {};

    if (status) {
      query.status = status;
    }

    if (plateText) {
      query.plateText = { $regex: plateText, $options: 'i' };
    }

    const skip = (parseInt(page) - 1) * parseInt(limit);
    const total = await Challan.countDocuments(query);

    const challans = await Challan.find(query)
      .populate({
        path: 'violationId',
        select: 'violationType cameraId timestamp imagePath'
      })
      .sort({ generatedAt: -1 })
      .skip(skip)
      .limit(parseInt(limit));

    res.status(200).json({
      success: true,
      challans,
      pagination: {
        total,
        page: parseInt(page),
        pages: Math.ceil(total / parseInt(limit)),
        limit: parseInt(limit)
      }
    });
  } catch (error) {
    console.error('Get challans error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching challans',
      error: error.message
    });
  }
};

/**
 * @desc    Get challan by ID
 * @route   GET /api/challans/:id
 * @access  Private
 */
const getChallanById = async (req, res) => {
  try {
    const challan = await Challan.findById(req.params.id)
      .populate({
        path: 'violationId',
        select: 'violationType cameraId timestamp imagePath licensePlate location'
      });

    if (!challan) {
      return res.status(404).json({
        success: false,
        message: 'Challan not found'
      });
    }

    res.status(200).json({
      success: true,
      challan
    });
  } catch (error) {
    console.error('Get challan error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching challan',
      error: error.message
    });
  }
};

/**
 * @desc    Update challan status
 * @route   PATCH /api/challans/:id
 * @access  Private (Admin/Officer)
 */
const updateChallanStatus = async (req, res) => {
  try {
    const { status } = req.body;

    if (!['UNPAID', 'PAID', 'CANCELLED'].includes(status)) {
      return res.status(400).json({
        success: false,
        message: 'Invalid status. Must be UNPAID, PAID, or CANCELLED'
      });
    }

    const updateData = { status };

    // Set paidAt if status is PAID
    if (status === 'PAID') {
      updateData.paidAt = new Date();
    }

    const challan = await Challan.findByIdAndUpdate(
      req.params.id,
      updateData,
      { new: true }
    ).populate('violationId');

    if (!challan) {
      return res.status(404).json({
        success: false,
        message: 'Challan not found'
      });
    }

    res.status(200).json({
      success: true,
      message: 'Challan status updated',
      challan
    });
  } catch (error) {
    console.error('Update challan error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error updating challan',
      error: error.message
    });
  }
};

/**
 * @desc    Get challan statistics
 * @route   GET /api/challans/stats
 * @access  Private
 */
const getChallanStats = async (req, res) => {
  try {
    const stats = await Challan.aggregate([
      {
        $group: {
          _id: '$status',
          count: { $sum: 1 },
          totalAmount: { $sum: '$amount' }
        }
      }
    ]);

    const totalPending = stats.find(s => s._id === 'UNPAID') || { count: 0, totalAmount: 0 };
    const totalPaid = stats.find(s => s._id === 'PAID') || { count: 0, totalAmount: 0 };
    const totalCancelled = stats.find(s => s._id === 'CANCELLED') || { count: 0, totalAmount: 0 };

    res.status(200).json({
      success: true,
      stats: {
        unpaid: { count: totalPending.count, amount: totalPending.totalAmount },
        paid: { count: totalPaid.count, amount: totalPaid.totalAmount },
        cancelled: { count: totalCancelled.count, amount: totalCancelled.totalAmount },
        total: {
          count: totalPending.count + totalPaid.count + totalCancelled.count,
          collectedAmount: totalPaid.totalAmount,
          pendingAmount: totalPending.totalAmount
        }
      }
    });
  } catch (error) {
    console.error('Get challan stats error:', error);
    res.status(500).json({
      success: false,
      message: 'Server error fetching challan statistics',
      error: error.message
    });
  }
};

module.exports = {
  getAllChallans,
  getChallanById,
  updateChallanStatus,
  getChallanStats
};
