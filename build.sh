#!/usr/bin/env bash
# exit on error
set -o errexit

echo "Installing requirements..."
pip install -r requirements.txt

echo "Collecting static files..."
python manage.py collectstatic --no-input

echo "Creating migrations..."
python manage.py makemigrations

echo "Running migrations..."
python manage.py migrate

echo "Build finished successfully!"
