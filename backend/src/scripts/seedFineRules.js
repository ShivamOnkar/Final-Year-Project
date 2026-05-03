/**
 * Seed script for Fine Rules
 * Run with: node src/scripts/seedFineRules.js
 */

require('dotenv').config();
const mongoose = require('mongoose');
const FineRule = require('../models/FineRule');

const fineRules = [
  {
    violationType: 'HELMET',
    baseAmount: 500,
    repeatMultiplier: 2,
    description: 'Riding two-wheeler without helmet',
    notes: 'As per Motor Vehicle Act',
    isActive: true
  },
  {
    violationType: 'TRIPLE_RIDE',
    baseAmount: 1000,
    repeatMultiplier: 1.5,
    description: 'More than two persons on a two-wheeler',
    notes: 'Maximum 2 adults allowed on two-wheeler',
    isActive: true
  },
  {
    violationType: 'RED_LIGHT',
    baseAmount: 2000,
    repeatMultiplier: 2,
    description: 'Jumping red light / signal violation',
    notes: 'Includes stop line crossing during red signal',
    isActive: true
  },
  {
    violationType: 'SPEEDING',
    baseAmount: 1500,
    repeatMultiplier: 1.5,
    description: 'Exceeding speed limit',
    notes: 'Speed measured via AI calibration',
    isActive: true
  },
  {
    violationType: 'OVERSPEED',
    baseAmount: 1500,
    repeatMultiplier: 1.5,
    description: 'Over speed violation',
    notes: 'Legacy type for overspeed',
    isActive: true
  },
  {
    violationType: 'WRONG_LANE',
    baseAmount: 500,
    repeatMultiplier: 1.25,
    description: 'Driving in wrong lane',
    notes: 'Includes one-way violations',
    isActive: true
  },
  {
    violationType: 'OTHER',
    baseAmount: 300,
    repeatMultiplier: 1.5,
    description: 'Other traffic violations',
    notes: 'Miscellaneous violations',
    isActive: true
  }
];

const seedFineRules = async () => {
  try {
    // Connect to MongoDB
    await mongoose.connect(process.env.MONGODB_URI);
    console.log('Connected to MongoDB');

    // Clear existing fine rules
    await FineRule.deleteMany({});
    console.log('Cleared existing fine rules');

    // Insert new fine rules
    const inserted = await FineRule.insertMany(fineRules);
    console.log(`Inserted ${inserted.length} fine rules:`);

    inserted.forEach(rule => {
      console.log(`  - ${rule.violationType}: Rs. ${rule.baseAmount} (x${rule.repeatMultiplier} repeat)`);
    });

    console.log('\nFine rules seeded successfully!');
    process.exit(0);
  } catch (error) {
    console.error('Error seeding fine rules:', error);
    process.exit(1);
  }
};

seedFineRules();
