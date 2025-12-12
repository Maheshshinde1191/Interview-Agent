#!/usr/bin/env python3
"""
Configuration loader that merges template config with environment variables.
This script replaces ${VAR_NAME} placeholders in config.template.json with actual environment variables.
"""

import json
import os
import re
import sys
from pathlib import Path

def load_template_config(template_path="config.json"):
    """Load the template configuration file."""
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"Template config file not found: {template_path}")
    
    # Handle UTF-8 BOM by using utf-8-sig encoding
    try:
        with open(template_path, 'r', encoding='utf-8-sig') as f:
            return json.load(f)
    except UnicodeDecodeError:
        # Fallback to regular UTF-8 if BOM handling fails
        with open(template_path, 'r', encoding='utf-8') as f:
            return json.load(f)

def substitute_environment_variables(config_data):
    """Recursively substitute ${VAR_NAME} placeholders with environment variables."""
    
    def substitute_value(value):
        if isinstance(value, str):
            # Find all ${VAR_NAME} patterns
            pattern = r'\$\{([^}]+)\}'
            matches = re.findall(pattern, value)
            
            for var_name in matches:
                env_value = os.getenv(var_name)
                if env_value is None:
                    print(f"WARNING: Environment variable {var_name} not found, keeping placeholder")
                    continue
                
                # Replace the placeholder with the environment variable value
                value = value.replace(f"${{{var_name}}}", env_value)
            
            return value
        elif isinstance(value, dict):
            return {k: substitute_value(v) for k, v in value.items()}
        elif isinstance(value, list):
            return [substitute_value(item) for item in value]
        else:
            return value
    
    return substitute_value(config_data)

def generate_config(template_path="config.json", output_path="config.json"):
    """Generate the final config.json from template and environment variables."""
    
    # If we're overwriting the same file, copy template first
    if template_path == output_path:
        temp_template = "config.template.tmp"
        print(f"Creating temporary template copy: {temp_template}")
        import shutil
        shutil.copy2(template_path, temp_template)
        template_path = temp_template
    
    print(f"Loading template configuration from: {template_path}")
    template_config = load_template_config(template_path)
    
    print("Substituting environment variables...")
    final_config = substitute_environment_variables(template_config)
    
    print(f"Writing final configuration to: {output_path}")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(final_config, f, indent=2, ensure_ascii=False)
    
    # Clean up temporary template file
    if template_path.endswith('.tmp') and os.path.exists(template_path):
        os.remove(template_path)
        print(f"Cleaned up temporary template: {template_path}")
    
    print("✅ Configuration file generated successfully!")
    
    # Validate that no placeholders remain
    config_str = json.dumps(final_config)
    remaining_placeholders = re.findall(r'\$\{([^}]+)\}', config_str)
    
    if remaining_placeholders:
        print("⚠️  WARNING: The following environment variables were not found:")
        for placeholder in set(remaining_placeholders):
            print(f"   - {placeholder}")
        print("   Please ensure all required environment variables are set.")
        return False
    else:
        print("✅ All environment variables successfully substituted!")
        return True

def validate_config(config_path="config.json"):
    """Validate that the generated config is valid JSON."""
    try:
        # Try with BOM handling first
        try:
            with open(config_path, 'r', encoding='utf-8-sig') as f:
                json.load(f)
        except UnicodeDecodeError:
            with open(config_path, 'r', encoding='utf-8') as f:
                json.load(f)
        print(f"✅ Configuration file {config_path} is valid JSON")
        return True
    except json.JSONDecodeError as e:
        print(f"❌ Configuration file {config_path} contains invalid JSON: {e}")
        return False
    except FileNotFoundError:
        print(f"❌ Configuration file {config_path} not found")
        return False

if __name__ == "__main__":
    # Load .env file if it exists
    env_file = Path(".env")
    if env_file.exists():
        print("Loading environment variables from .env file...")
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    os.environ[key] = value
    
    # Generate configuration
    success = generate_config()
    
    # Validate the generated configuration
    if success:
        validate_config()
    
    sys.exit(0 if success else 1)