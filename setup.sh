#!/bin/bash

# Friday FM - Setup Script
# Automated setup for development environment

set -e

echo "================================================"
echo "Friday FM - Setup Script"
echo "================================================"
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version || { echo "Error: Python 3 not found. Please install Python 3.10+"; exit 1; }

# Check FFmpeg
echo "Checking FFmpeg..."
ffmpeg -version > /dev/null 2>&1 || { echo "Warning: FFmpeg not found. Audio processing may fail."; }

# Create virtual environment
echo ""
echo "Creating virtual environment..."
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo ""
echo "Installing dependencies..."
pip install -r requirements.txt

# Create .env if it doesn't exist
echo ""
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✓ .env file created"
    echo "⚠  Please edit .env and add your API keys!"
else
    echo "✓ .env file already exists"
fi

# Initialize data files
echo ""
echo "Initializing data files..."
mkdir -p data recordings temp static/audio
if [ ! -f "data/shoutouts.json" ]; then
    echo "[]" > data/shoutouts.json
fi
if [ ! -f "data/episodes.json" ]; then
    echo "[]" > data/episodes.json
fi
echo "✓ Data files initialized"

# Create .gitkeep files
touch recordings/.gitkeep
touch temp/.gitkeep
touch static/audio/.gitkeep

# Initialize git if not already
echo ""
if [ ! -d ".git" ]; then
    echo "Initializing git repository..."
    git init
    echo "✓ Git repository initialized"
else
    echo "✓ Git repository already initialized"
fi

# Validate configuration
echo ""
echo "Validating configuration..."
if python -c "from config import Config; Config.validate()" 2>/dev/null; then
    echo "✓ Configuration validated successfully"
else
    echo "⚠  Configuration validation failed"
    echo "   Please edit .env with your API keys and run:"
    echo "   python -c 'from config import Config; Config.validate()'"
fi

# Print success message
echo ""
echo "================================================"
echo "✓ Setup Complete!"
echo "================================================"
echo ""
echo "Next steps:"
echo "1. Edit .env and add your API keys"
echo "2. Run 'source venv/bin/activate' to activate the virtual environment"
echo "3. Run 'python app.py' to start the development server"
echo "4. Visit http://localhost:5000 in your browser"
echo ""
echo "For deployment instructions, see DEPLOYMENT.md"
echo ""
