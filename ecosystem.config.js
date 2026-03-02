// PM2 ecosystem config — manages all 4 MedGraph.AI services
//
// Usage:
//   npm install -g pm2
//   pm2 start ecosystem.config.js
//   pm2 save && pm2 startup   (auto-restart on reboot)
//   pm2 logs                  (tail all logs)
//   pm2 status                (service health)

module.exports = {
  apps: [
    {
      name: 'medgraph-auth',
      script: 'npx',
      args: 'tsx server.ts',
      cwd: './',
      env: { NODE_ENV: 'production', PORT: 3000 },
      restart_delay: 3000,
      max_restarts: 10,
    },
    {
      name: 'medgraph-api',
      interpreter: 'none',
      script: '.venv/bin/uvicorn',
      args: 'main:app --host 0.0.0.0 --port 8000 --workers 2',
      cwd: './backend',
      env: { PYTHONUNBUFFERED: '1' },
      restart_delay: 3000,
      max_restarts: 10,
    },
    {
      name: 'medgraph-alerts',
      script: 'server.js',
      cwd: './backend/alerts-service',
      env: { NODE_ENV: 'production' },
      restart_delay: 3000,
      max_restarts: 10,
    },
  ],
};
