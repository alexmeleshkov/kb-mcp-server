#!/bin/bash
# Build script for production deployment

set -e

echo "Building frontend..."
cd frontend
npm install
npm run build

echo "Copying frontend build to backend..."
rm -rf ../backend/static
cp -r dist ../backend/static

echo "Build complete! Ready for deployment."
echo ""
echo "To deploy to Heroku:"
echo "  cd backend"
echo "  heroku create your-app-name"
echo "  heroku config:set ANTHROPIC_API_KEY=your-key"
echo "  git init (if not already)"
echo "  git add ."
echo "  git commit -m 'Initial deploy'"
echo "  git push heroku main"
