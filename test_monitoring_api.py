#!/usr/bin/env python3
"""Test the monitoring API directly"""
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))

from cps import config

print("=" * 60)
print("API Configuration")
print("=" * 60)
print(f"API Backend Enabled: {config.config_use_api_backend}")
print(f"API URL: {config.config_api_url}")
print(f"API Key: {config.config_api_key[:10] if config.config_api_key else 'Not set'}...")
print()

if not config.config_use_api_backend:
    print("ERROR: API backend is not enabled!")
    sys.exit(1)

if not config.config_api_url or not config.config_api_key:
    print("ERROR: API URL or Key not configured!")
    sys.exit(1)

# Test the API
import requests

print("=" * 60)
print("Testing Monitoring API")
print("=" * 60)

# Get a monitoring ID from the database
from cps import ub, db as calibre_db_module

ub.init_db(config.config_calibre_dir)

# Find a request with a monitoring_id
request = ub.session.query(ub.BookRequest)\
    .filter(ub.BookRequest.monitoring_id.isnot(None))\
    .first()

if not request:
    print("No requests with monitoring_id found in database")
    sys.exit(0)

print(f"Found request ID: {request.id}")
print(f"Monitoring ID: {request.monitoring_id}")
print(f"Current status: {request.status}")
print()

# Test the API call
api_url = f"{config.config_api_url}/api/v1/monitoring/{request.monitoring_id}"
headers = {'X-API-Key': config.config_api_key}

print(f"API URL: {api_url}")
print("Calling API...")
print()

try:
    response = requests.get(api_url, headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    print()
    print("Response Body:")
    print("-" * 60)
    print(response.text)
    print("-" * 60)
    print()

    if response.status_code == 200:
        try:
            data = response.json()
            print("Parsed JSON:")
            import json
            print(json.dumps(data, indent=2))
        except:
            print("Could not parse as JSON")

except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
