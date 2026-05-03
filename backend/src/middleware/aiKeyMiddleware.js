/**
 * Middleware to validate AI API key for AI service ingestion endpoints
 * Protects endpoints that receive data from AI microservices
 */
const aiKeyMiddleware = (req, res, next) => {
  const aiKey = req.headers['x-ai-key'];
  const expectedKey = process.env.AI_API_KEY;

  // Check if AI_API_KEY is configured
  if (!expectedKey) {
    console.warn('Warning: AI_API_KEY not set in environment variables');
    return res.status(500).json({
      success: false,
      message: 'AI endpoint not configured. Set AI_API_KEY in environment.'
    });
  }

  // Validate the provided key
  if (!aiKey) {
    return res.status(401).json({
      success: false,
      message: 'Missing X-AI-KEY header'
    });
  }

  if (aiKey !== expectedKey) {
    return res.status(401).json({
      success: false,
      message: 'Invalid AI API key'
    });
  }

  next();
};

module.exports = aiKeyMiddleware;
