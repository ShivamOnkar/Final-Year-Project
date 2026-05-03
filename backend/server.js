require('dotenv').config();
const http = require('http');
const { Server } = require('socket.io');
const app = require('./src/app');
const connectDB = require('./src/config/db');

const PORT = process.env.PORT || 5001;
const FRONTEND_URL = process.env.FRONTEND_URL || 'http://localhost:3000';

// Create HTTP server
const server = http.createServer(app);

// Initialize Socket.IO with CORS configuration
const io = new Server(server, {
  cors: {
    origin: FRONTEND_URL,
    methods: ['GET', 'POST'],
    credentials: true
  }
});

// Make io accessible in routes via app.set
app.set('io', io);

// Socket.IO connection handling
io.on('connection', (socket) => {
  console.log(`🔌 Client connected: ${socket.id}`);

  // Handle client joining a room (e.g., for camera-specific updates)
  socket.on('join:camera', (cameraId) => {
    socket.join(`camera:${cameraId}`);
    console.log(`📷 Client ${socket.id} joined camera room: ${cameraId}`);
  });

  // Handle client leaving a room
  socket.on('leave:camera', (cameraId) => {
    socket.leave(`camera:${cameraId}`);
    console.log(`📷 Client ${socket.id} left camera room: ${cameraId}`);
  });

  // Handle disconnection
  socket.on('disconnect', (reason) => {
    console.log(`🔌 Client disconnected: ${socket.id} (${reason})`);
  });

  // Handle errors
  socket.on('error', (error) => {
    console.error(`Socket error for ${socket.id}:`, error);
  });
});

// Connect to database
connectDB();

// Start server
server.listen(PORT, () => {
  console.log('═'.repeat(50));
  console.log(`🚀 Server running on port ${PORT}`);
  console.log(`📍 Environment: ${process.env.NODE_ENV || 'development'}`);
  console.log(`🌐 API URL: http://localhost:${PORT}`);
  console.log(`🔌 Socket.IO enabled`);
  console.log(`🎯 Frontend URL: ${FRONTEND_URL}`);
  console.log('═'.repeat(50));
});

// Handle unhandled promise rejections
process.on('unhandledRejection', (err) => {
  console.error('Unhandled Rejection:', err);
});

// Handle uncaught exceptions
process.on('uncaughtException', (err) => {
  console.error('Uncaught Exception:', err);
  process.exit(1);
});
