# Hybrid Traffic Safety Management System

A full-stack MERN (MongoDB, Express, React, Node.js) web application with integrated AI microservices for automated traffic violation detection. The system combines real-time computer vision with a role-based management dashboard.

**Current Status: Phase 2 — AI Integration Complete**

---

## Architecture Overview

```
hybrid-traffic/
├── backend/          # Node.js + Express + MongoDB REST API (port 5001)
├── frontend/         # React + MUI dashboard (port 3000)
└── ai-services/      # Python FastAPI AI detection engine (port 8010)
```

Data flow:
```
Video Source → AI Service (YOLO + OCR) → Backend API → Frontend Dashboard
                    ↓ Socket.IO real-time events ↑
```

---

## Features

### Phase 1 — Core System (Complete)

**Backend**
- JWT-based authentication with bcrypt password hashing
- Role-based access control (Admin, Officer, Viewer)
- RESTful API for violations, users, and dashboard statistics
- Image upload support via Multer
- MongoDB with Mongoose ODM

**Frontend**
- Protected routes with role-based UI rendering
- Dashboard with statistics and Recharts data visualization
- Violation management — list, view, create, update, delete
- User management (Admin only)
- Advanced filtering and search

### Phase 2 — AI Integration (Complete)

**AI Detection Engine** (`ai-services/app.py`)
- Helmet violation detection (custom-trained YOLO model)
- Triple-ride detection (3+ persons on one motorcycle)
- Automatic Number Plate Recognition (ANPR)
- Auto-rickshaw false-positive filtering
- Per-violation cooldown deduplication (5 seconds)
- Multi-frame plate consensus across video frames

**ANPR Pipeline** (layered for maximum accuracy)
1. Custom YOLO plate detector (`models/plate_detector.pt`)
2. Real-ESRGAN neural super-resolution (4x upscale, fallback: Lanczos)
3. Global frame enhancement — bilateral denoise → unsharp mask → CLAHE
4. Plate deskew via Hough line angle detection
5. Multi-pass OCR — 8 thresholding variants (OTSU, adaptive, morphological, inverted, stretched)
6. Indian plate format scoring (state codes, digit patterns)
7. Levenshtein consensus across OCR variants

**Backend — New Phase 2 Routes**
- AI violation ingestion from detection services
- Camera management (MP4, RTSP, webcam sources)
- Challan/fine generation with rule-based amounts
- Traffic congestion tracking
- Alerting system
- Video file upload and processing jobs

**Frontend — New Phase 2 Pages**
- **Video Analysis** — drag-and-drop upload with Socket.IO real-time progress
- **Challans** — fine management and status tracking
- **Alerts** — system alert monitoring
- **Camera Config** — camera source configuration
- **Live Violations** — real-time violation feed component

---

## Tech Stack

### Backend (`backend/`)
| Package | Version | Purpose |
|---------|---------|---------|
| Node.js | LTS | Runtime |
| Express.js | ^4.18 | HTTP framework |
| MongoDB + Mongoose | ^8.0 | Database + ODM |
| Socket.IO | ^4.8 | Real-time events |
| JWT | ^9.0 | Authentication |
| Bcrypt | ^5.1 | Password hashing |
| Multer | ^1.4 | File uploads |
| UUID | ^13.0 | ID generation |
| Morgan | ^1.10 | Request logging |

### Frontend (`frontend/`)
| Package | Version | Purpose |
|---------|---------|---------|
| React | ^19.2 | UI framework |
| React Router DOM | ^7.10 | Routing |
| MUI (Material-UI) | ^7.3 | Component library |
| Socket.IO Client | ^4.8 | Real-time connection |
| Axios | ^1.13 | HTTP client |
| Recharts | ^3.5 | Data charts |
| Tailwind CSS | ^3.4 | Utility styling |

### AI Services (`ai-services/`)
| Package | Version | Purpose |
|---------|---------|---------|
| FastAPI | ^0.135 | HTTP API framework |
| Uvicorn | ^0.42 | ASGI server |
| Ultralytics (YOLO) | ^8.4 | Object detection |
| PyTorch | ^2.11 | Deep learning |
| OpenCV | ^4.13 | Image processing |
| EasyOCR | ^1.7 | License plate text |
| Real-ESRGAN | optional | Super-resolution for plates |
| HTTPX | ^0.28 | Async HTTP client |
| Pydantic | ^2.12 | Data validation |

---

## Project Structure

```
hybrid-traffic/
├── backend/
│   ├── src/
│   │   ├── config/
│   │   │   └── db.js                    # MongoDB connection
│   │   ├── controllers/
│   │   │   ├── authController.js
│   │   │   ├── userController.js
│   │   │   ├── violationController.js
│   │   │   ├── dashboardController.js
│   │   │   ├── aiViolationController.js # Phase-2: AI ingestion
│   │   │   ├── cameraController.js      # Phase-2: Camera management
│   │   │   ├── challanController.js     # Phase-2: Challans/fines
│   │   │   ├── congestionController.js  # Phase-2: Congestion data
│   │   │   ├── alertController.js       # Phase-2: Alerts
│   │   │   └── videoController.js       # Phase-2: Video jobs
│   │   ├── middleware/
│   │   │   ├── authMiddleware.js        # JWT verification
│   │   │   ├── roleMiddleware.js        # RBAC enforcement
│   │   │   ├── uploadMiddleware.js      # Multer config
│   │   │   └── aiKeyMiddleware.js       # AI service auth key
│   │   ├── models/
│   │   │   ├── User.js
│   │   │   ├── Violation.js             # Supports both MANUAL + AI sources
│   │   │   ├── Camera.js                # Phase-2: Camera registry
│   │   │   ├── Challan.js               # Phase-2: Fine records
│   │   │   ├── Congestion.js            # Phase-2: Traffic density
│   │   │   ├── Alert.js                 # Phase-2: System alerts
│   │   │   └── FineRule.js              # Phase-2: Fine amount rules
│   │   ├── routes/
│   │   │   ├── authRoutes.js
│   │   │   ├── userRoutes.js
│   │   │   ├── violationRoutes.js
│   │   │   ├── dashboardRoutes.js
│   │   │   ├── aiRoutes.js              # Phase-2: POST /api/ai/violations
│   │   │   ├── cameraRoutes.js          # Phase-2: Camera CRUD
│   │   │   ├── challanRoutes.js         # Phase-2: Challan CRUD
│   │   │   ├── congestionRoutes.js      # Phase-2: Congestion data
│   │   │   ├── alertRoutes.js           # Phase-2: Alerts
│   │   │   └── videoRoutes.js           # Phase-2: Video upload/jobs
│   │   └── scripts/
│   │       ├── seed.js                  # DB seed (users + sample violations)
│   │       └── seedFineRules.js         # Seed fine amount rules
│   ├── uploads/                         # Local file storage
│   ├── .env
│   └── server.js                        # Entry point (Socket.IO attached here)
│
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   └── axiosClient.js           # Configured Axios instance
│   │   ├── components/
│   │   │   ├── Layout/
│   │   │   │   ├── MainLayout.js
│   │   │   │   ├── Navbar.js
│   │   │   │   └── Sidebar.js
│   │   │   ├── LiveViolations.js        # Real-time violation feed
│   │   │   └── ProtectedRoute.js
│   │   ├── context/
│   │   │   ├── AuthContext.js           # JWT auth state
│   │   │   └── SocketContext.js         # Socket.IO connection
│   │   └── pages/
│   │       ├── Login.js
│   │       ├── Dashboard.js
│   │       ├── ViolationsList.js
│   │       ├── ViolationDetail.js
│   │       ├── AddViolation.js
│   │       ├── UserManagement.js
│   │       ├── VideoAnalysis.js         # Phase-2: Video upload + job tracking
│   │       ├── Challans.js              # Phase-2: Fine management
│   │       ├── Alerts.js                # Phase-2: Alert monitoring
│   │       └── CameraConfig.js          # Phase-2: Camera source config
│   ├── tailwind.config.js
│   └── package.json
│
└── ai-services/
    ├── app.py                           # Unified FastAPI app (port 8010) — PRIMARY
    ├── common/
    │   ├── config.py                    # All env-driven configuration
    │   ├── contracts.py                 # Pydantic data models (ViolationEvent etc.)
    │   ├── utils.py                     # Image encode/decode, IoU, head region
    │   ├── drawing.py                   # Annotation drawing helpers
    │   └── tracker.py                   # BoT-SORT object tracker
    ├── orchestrator/
    │   ├── orchestrator.py              # Coordinates all detection pipelines
    │   ├── rules.py                     # Dedup, congestion, speed, stop-line rules
    │   └── stream_reader.py             # Video/stream frame reader
    ├── helmet-service/main.py           # Standalone helmet microservice (port 8001)
    ├── triple-ride-service/main.py      # Standalone triple-ride microservice (port 8002)
    ├── anpr-service/main.py             # Standalone ANPR microservice (port 8003)
    ├── models/
    │   ├── helmet_detector.pt           # Custom-trained helmet YOLO model
    │   └── plate_detector.pt            # Custom-trained plate YOLO model
    ├── yolo11s.pt                       # Base COCO model for person/motorcycle
    ├── setup_models.py                  # Model download/setup script
    ├── train_helmet_model.py            # Helmet model training script
    ├── train_plate_model.py             # Plate model training script
    ├── colab_train_helmet.ipynb         # Google Colab helmet training notebook
    ├── colab_train_plate.ipynb          # Google Colab plate training notebook
    ├── cleanup.py                       # Dataset/artifact cleanup utility
    ├── .env                             # AI services configuration
    └── requirements.txt                 # Python dependencies
```

---

## AI Detection Pipeline

### Unified App Mode (Recommended — `app.py`)

Single process, all models loaded in memory. Runs on port 8010.

```
Video Frame
    │
    ▼
Frame Enhancement (bilateral → unsharp mask → CLAHE)
    │
    ├─► COCO Model (yolo11s) — detect persons + motorcycles
    │       │
    │       ├─► Filter auto-rickshaws (aspect ratio + area heuristics)
    │       └─► Match riders to motorcycles (IoU + overlap + position checks)
    │
    ├─► Helmet Model (custom) — detect helmeted heads
    │       └─► Fuse with rider boxes → HELMET / NO HELMET per rider
    │
    ├─► Triple Ride — count riders per motorcycle (≥3 = violation)
    │
    └─► ANPR (on violation frames only)
            ├─► Plate Model (custom) — locate plate bbox
            ├─► Plate crop → ESRGAN 4x SR → bilateral → unsharp → CLAHE → deskew
            ├─► Multi-pass OCR (8 threshold variants × EasyOCR)
            ├─► Indian plate format scoring
            └─► Multi-frame Levenshtein consensus
```

### Microservices Mode (Distributed deployment)

Each service runs independently:
- Helmet Service: `http://localhost:8001`
- Triple Ride Service: `http://localhost:8002`
- ANPR Service: `http://localhost:8003`

The Orchestrator (`orchestrator/orchestrator.py`) supports both modes via `direct_mode` flag.

---

## Prerequisites

- Node.js (LTS)
- MongoDB (local, `localhost:27017`)
- Python 3.12+
- pip / virtualenv

---

## Installation & Setup

### 1. Clone the repository

```bash
cd /Volumes/Dev/hybrid-traffic
```

### 2. Backend Setup

```bash
cd backend
npm install

# Seed database (creates users + sample violations)
npm run seed

# Optionally seed fine rules
node src/scripts/seedFineRules.js

# Start backend
npm run dev
```

Backend runs at `http://localhost:5001`

### 3. Frontend Setup

```bash
cd frontend
npm install
npm start
```

Frontend runs at `http://localhost:3000`

### 4. AI Services Setup

```bash
cd ai-services

# Create virtualenv
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Download/verify model files
python setup_models.py

# Start unified AI service
KMP_DUPLICATE_LIB_OK=TRUE python3 -m uvicorn app:app --host 0.0.0.0 --port 8010
```

AI service runs at `http://localhost:8010`

---

## Environment Variables

### Backend (`backend/.env`)

```env
PORT=5001
MONGODB_URI=mongodb://localhost:27017/hybrid_traffic
JWT_SECRET=your_jwt_secret_key_change_in_production_12345
NODE_ENV=development

# Phase-2: AI Integration
AI_API_KEY=hybrid_traffic_ai_key_2024_secure
AI_SERVICE_URL=http://localhost:8010
FRONTEND_URL=http://localhost:3000
```

### Frontend (`frontend/.env`)

```env
REACT_APP_API_URL=http://localhost:5001/api
REACT_APP_SOCKET_URL=http://localhost:5001
```

### AI Services (`ai-services/.env`)

```env
# Backend
BACKEND_URL=http://localhost:5001
AI_API_KEY=hybrid_traffic_ai_key_2024_secure

# Microservice URLs (used only in HTTP mode)
HELMET_SERVICE_URL=http://localhost:8001
TRIPLE_RIDE_SERVICE_URL=http://localhost:8002
ANPR_SERVICE_URL=http://localhost:8003

# Model paths (relative to ai-services/)
YOLO_MODEL_PATH=yolo11s.pt
HELMET_MODEL_PATH=models/helmet_detector.pt
PLATE_MODEL_PATH=models/plate_detector.pt

# Detection thresholds
HELMET_CONFIDENCE_THRESHOLD=0.45
HELMET_HEAD_CONFIDENCE=0.35
TRIPLE_RIDE_CONFIDENCE_THRESHOLD=0.5
PLATE_CONFIDENCE_THRESHOLD=0.4
OCR_CONFIDENCE_THRESHOLD=0.3
NMS_IOU_THRESHOLD=0.45

# Frame processing
FRAME_SAMPLE_FPS=3
FRAME_RESIZE_WIDTH=1280

# Deduplication
DEDUP_WINDOW_SECONDS=30
```

---

## API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/auth/login` | User login |
| POST | `/api/auth/register` | Register new user |
| GET | `/api/auth/me` | Get current user |

### Users (Admin only)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/users` | Get all users |
| GET | `/api/users/:id` | Get user by ID |
| POST | `/api/users` | Create user |
| PATCH | `/api/users/:id` | Update user |
| DELETE | `/api/users/:id` | Delete user |

### Violations
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/violations` | Get all violations (filterable) |
| GET | `/api/violations/:id` | Get violation by ID |
| POST | `/api/violations` | Create violation (Admin/Officer) |
| PATCH | `/api/violations/:id` | Update violation (Admin/Officer) |
| DELETE | `/api/violations/:id` | Delete violation (Admin only) |

### Dashboard
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/dashboard/summary` | Dashboard statistics |
| GET | `/api/dashboard/stats` | Filtered statistics |

### AI Ingestion (Phase 2)
| Method | Endpoint | Description | Auth |
|--------|----------|-------------|------|
| POST | `/api/ai/violations` | Receive violation from AI service | X-AI-KEY header |

### Cameras (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/cameras` | List cameras |
| GET | `/api/cameras/:id` | Get camera |
| POST | `/api/cameras` | Register camera |
| PATCH | `/api/cameras/:id` | Update camera |
| DELETE | `/api/cameras/:id` | Remove camera |

### Challans (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/challans` | List challans |
| GET | `/api/challans/:id` | Get challan |
| POST | `/api/challans` | Issue challan |
| PATCH | `/api/challans/:id` | Update status |

### Congestion (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/congestion` | Get congestion data |
| POST | `/api/congestion` | Submit congestion update (AI service) |

### Alerts (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/alerts` | List alerts |
| PATCH | `/api/alerts/:id` | Acknowledge alert |

### Video Processing (Phase 2)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/video/upload` | Upload video file |
| GET | `/api/video/jobs` | List processing jobs |
| GET | `/api/video/jobs/:id` | Get job status |

### AI Service Direct Endpoints (port 8010)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health + model status |
| POST | `/api/process-video` | Start video analysis job |
| GET | `/api/job/:jobId` | Get job status |
| GET | `/api/jobs` | List all jobs |

---

## Data Models

### Violation
```
licensePlate, violationType (HELMET/TRIPLE_RIDE/RED_LIGHT/OVERSPEED/WRONG_LANE/OTHER),
location, timestamp, imagePath, status (PENDING/REVIEWED/FINED/DISMISSED),
notes, createdBy, source (MANUAL/AI), cameraId, trackId, confidence
```

### Camera
```
cameraId, location, description, isActive, latitude, longitude,
sourceType (MP4/RTSP/WEBCAM), sourcePath, calibration, stopLine
```

### Challan
```
challanId, violationId, plateText, amount, status (UNPAID/PAID/CANCELLED),
repeatCount, generatedAt, paidAt
```

### FineRule
```
violationType, baseAmount, repeatMultiplier
```

### Alert
```
type, message, severity, cameraId, violationId, acknowledged, timestamp
```

### Congestion
```
cameraId, level (LOW/MEDIUM/HIGH/CRITICAL), vehicleCount, windowStart, windowEnd
```

---

## Default Login Credentials

After seeding:

| Role | Email | Password |
|------|-------|----------|
| Admin | `admin@traffic.com` | `admin123` |
| Officer | `john@traffic.com` | `officer123` |
| Viewer | `viewer@traffic.com` | `viewer123` |

---

## Features by Role

| Feature | Admin | Officer | Viewer |
|---------|-------|---------|--------|
| Dashboard | ✓ | ✓ | ✓ |
| View violations | ✓ | ✓ | ✓ |
| Create violations | ✓ | ✓ | ✗ |
| Update violation status | ✓ | ✓ | ✗ |
| Delete violations | ✓ | ✗ | ✗ |
| User management | ✓ | ✗ | ✗ |
| Camera config | ✓ | ✓ | ✗ |
| Challan management | ✓ | ✓ | ✓ |
| Video analysis | ✓ | ✓ | ✗ |
| Alerts | ✓ | ✓ | ✓ |

---

## Running the Full System

### Step 1 — Start MongoDB

```bash
brew services start mongodb-community
```

### Step 2 — Start backend

```bash
cd backend
npm run dev
```

### Step 3 — Start frontend

```bash
cd frontend
npm start
```

### Step 4 — Start AI service

```bash
cd ai-services
source venv/bin/activate
KMP_DUPLICATE_LIB_OK=TRUE python3 -m uvicorn app:app --host 0.0.0.0 --port 8010
```

### Step 5 — Open browser

Navigate to `http://localhost:3000` and login.

To test AI detection, go to **Video Analysis**, upload an MP4 file, and watch violations appear in real-time via Socket.IO.

---

## Model Training

Custom models were trained using Roboflow datasets.

### Helmet Model

```bash
# Local training
python ai-services/train_helmet_model.py

# Google Colab (recommended — GPU)
# Open: ai-services/colab_train_helmet.ipynb
```

### Plate Detection Model

```bash
# Local training
python ai-services/train_plate_model.py

# Google Colab
# Open: ai-services/colab_train_plate.ipynb
```

Model outputs are saved to `ai-services/models/`.

---

## Database Seeding

```bash
cd backend

# Seed users + sample violations
npm run seed

# Seed fine rules
node src/scripts/seedFineRules.js
```

The seed creates:
- 4 users (Admin, 2 Officers, Viewer)
- 20 sample violations (mixed types, dates, statuses)

---

## Troubleshooting

### MongoDB connection fails
```bash
brew services start mongodb-community
# Verify: mongosh mongodb://localhost:27017/hybrid_traffic
```

### AI models not found
```bash
cd ai-services
python setup_models.py
# Verify: ls models/
```

### KMP duplicate lib error (macOS)
```bash
KMP_DUPLICATE_LIB_OK=TRUE python3 -m uvicorn app:app --host 0.0.0.0 --port 8010
```

### CORS issues
- Ensure `FRONTEND_URL` is set correctly in `backend/.env`
- AI service allows all origins by default (`allow_origins=["*"]`)

### Port conflicts
- Backend: Change `PORT` in `backend/.env`
- AI service: Change `--port 8010` in uvicorn command
- Frontend: React prompts to choose alternate port automatically

### Real-ESRGAN not available
The ANPR pipeline falls back automatically to OpenCV Lanczos upscaling — plate reading still works, just at lower resolution.

---

## Academic Context

This project is an academic implementation demonstrating:

- Full-stack MERN development with Phase-based delivery
- RESTful API design with RBAC
- Real-time communication via Socket.IO
- Computer vision pipeline: YOLO + OCR + super-resolution
- Custom model training with Ultralytics and Roboflow
- Microservices architecture (modular AI services)
- Advanced image processing: CLAHE, bilateral filter, unsharp mask, deskew

## License

Academic project.

## Authors

Academic Project — Hybrid Traffic Safety Management System
