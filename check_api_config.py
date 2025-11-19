#!/usr/bin/env python3
"""
Quick diagnostic script to check and update API configuration
"""
import sys
sys.path.insert(0, '.')

from cps import config_sql, ub

# Initialize database
ub.init_db('/usr/src/calibre-web/cps/app.db')

# Load config (secret_key can be empty for this operation)
config = config_sql.load_configuration(ub.session, secret_key='')

print("=" * 60)
print("Current API Backend Configuration")
print("=" * 60)
print(f"Use API Backend: {config.config_use_api_backend}")
print(f"API URL: {config.config_api_url}")
print(f"API Key: {'***' + config.config_api_key[-4:] if config.config_api_key else 'Not set'}")
print(f"Cache Hours: {config.config_api_cache_hours}")
print(f"Max Page: {config.config_api_max_page}")
print("=" * 60)

# Check if URL needs updating
if config.config_api_url != 'https://bookwarehouse.arkyn.tech':
    print(f"\nCurrent URL is: {config.config_api_url}")
    print("Expected URL is: https://bookwarehouse.arkyn.tech")

    response = input("\nWould you like to update to BookWarehouse API? (y/n): ")
    if response.lower() == 'y':
        config.config_api_url = 'https://bookwarehouse.arkyn.tech'
        config.save()
        print("✓ API URL updated successfully!")
        print(f"New URL: {config.config_api_url}")
    else:
        print("No changes made.")
else:
    print("\n✓ API URL is already set to BookWarehouse API")
