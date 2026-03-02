/**
 * middleware/auth.js — JWT verification middleware
 *
 * Verifies the Bearer token using the same JWT_SECRET and HS256 algorithm
 * as the Python FastAPI backend (backend/app/core/security.py).
 * Attaches decoded payload to req.user on success.
 */

'use strict';

const jwt = require('jsonwebtoken');

const JWT_SECRET = process.env.JWT_SECRET || 'medgraph-dev-secret-change-in-production';
const JWT_ALGORITHM = 'HS256';

/**
 * Express middleware — requires a valid Bearer JWT.
 * Returns 401 if missing/invalid, 403 if expired.
 */
function requireAuth(req, res, next) {
  const authHeader = req.headers.authorization || '';
  if (!authHeader.startsWith('Bearer ')) {
    return res.status(401).json({ detail: 'Missing or malformed Authorization header.' });
  }

  const token = authHeader.slice(7);
  try {
    const payload = jwt.verify(token, JWT_SECRET, { algorithms: [JWT_ALGORITHM] });
    req.user = payload;
    next();
  } catch (err) {
    if (err.name === 'TokenExpiredError') {
      return res.status(403).json({ detail: 'Token has expired.' });
    }
    return res.status(401).json({ detail: 'Invalid token.' });
  }
}

module.exports = { requireAuth };
