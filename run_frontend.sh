#!/bin/bash

# VLSI Interview Platform - Frontend Startup Script

cd "$(dirname "$0")/frontend"

# Check if Flutter is installed
if ! command -v flutter &> /dev/null; then
    echo "Flutter is not installed!"
    echo "Please install Flutter from https://flutter.dev/docs/get-started/install"
    exit 1
fi

# Get dependencies
echo "Getting Flutter dependencies..."
flutter pub get

echo ""
echo "Starting VLSI Interview Platform Frontend..."
echo ""

# Run the app
# Uncomment the appropriate line for your target platform
flutter run -d chrome  # Web
# flutter run           # Mobile (connected device)
# flutter run -d windows  # Windows desktop
# flutter run -d macos    # macOS desktop
# flutter run -d linux    # Linux desktop
