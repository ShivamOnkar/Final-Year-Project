require('dotenv').config({ path: require('path').resolve(__dirname, '../../.env') });
const mongoose = require('mongoose');
const User = require('../models/User');
const Violation = require('../models/Violation');
const connectDB = require('../config/db');

const seedDatabase = async () => {
  try {
    console.log('🌱 Starting database seeding...');

    // Connect to database
    await connectDB();

    // Clear existing data
    console.log('🗑️  Clearing existing data...');
    await User.deleteMany({});
    await Violation.deleteMany({});

    // Create users
    console.log('👥 Creating users...');

    const admin = await User.create({
      name: 'Admin User',
      email: 'admin@traffic.com',
      passwordHash: 'admin123',
      role: 'ADMIN'
    });

    const officer1 = await User.create({
      name: 'Officer John',
      email: 'john@traffic.com',
      passwordHash: 'officer123',
      role: 'OFFICER'
    });

    const officer2 = await User.create({
      name: 'Officer Sarah',
      email: 'sarah@traffic.com',
      passwordHash: 'officer123',
      role: 'OFFICER'
    });

    const viewer = await User.create({
      name: 'Viewer User',
      email: 'viewer@traffic.com',
      passwordHash: 'viewer123',
      role: 'VIEWER'
    });

    console.log('✅ Users created successfully');

    // Create sample violations
    console.log('🚨 Creating sample violations...');

    const violationTypes = ['HELMET', 'TRIPLE_RIDE', 'RED_LIGHT', 'OVERSPEED', 'WRONG_LANE'];
    const locations = [
      'Main Street & 5th Avenue',
      'Highway 101 North',
      'Downtown Center',
      'Airport Road Junction',
      'City Mall Crossing'
    ];
    const statuses = ['PENDING', 'REVIEWED', 'FINED', 'DISMISSED'];

    const violations = [];

    // Create 20 sample violations with varying dates
    for (let i = 0; i < 20; i++) {
      const randomDaysAgo = Math.floor(Math.random() * 30);
      const timestamp = new Date();
      timestamp.setDate(timestamp.getDate() - randomDaysAgo);

      violations.push({
        licensePlate: `ABC${1000 + i}`,
        violationType: violationTypes[Math.floor(Math.random() * violationTypes.length)],
        location: locations[Math.floor(Math.random() * locations.length)],
        timestamp,
        createdBy: [admin._id, officer1._id, officer2._id][Math.floor(Math.random() * 3)],
        status: statuses[Math.floor(Math.random() * statuses.length)],
        notes: i % 3 === 0 ? 'Clear violation captured by camera' : undefined
      });
    }

    await Violation.insertMany(violations);
    console.log('✅ Sample violations created successfully');

    console.log('\n📊 Seed Summary:');
    console.log('================');
    console.log('👤 Admin:');
    console.log('   Email: admin@traffic.com');
    console.log('   Password: admin123');
    console.log('\n👮 Officers:');
    console.log('   Email: john@traffic.com / Password: officer123');
    console.log('   Email: sarah@traffic.com / Password: officer123');
    console.log('\n👁️  Viewer:');
    console.log('   Email: viewer@traffic.com / Password: viewer123');
    console.log('\n🚨 Violations: 20 sample violations created');
    console.log('\n✅ Database seeded successfully!');

    process.exit(0);
  } catch (error) {
    console.error('❌ Error seeding database:', error);
    process.exit(1);
  }
};

seedDatabase();
