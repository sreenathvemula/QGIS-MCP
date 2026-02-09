#!/usr/bin/env python3
"""
QGIS MCP Launcher - Sets up environment and launches the MCP server
"""
import os
import sys

# QGIS installation directory
OSGEO4W_ROOT = r"C:\Program Files\QGIS 3.40.3"

# Add QGIS bins to PATH first
os.environ['PATH'] = os.pathsep.join([
    os.path.join(OSGEO4W_ROOT, 'bin'),
    os.path.join(OSGEO4W_ROOT, 'apps', 'qgis', 'bin'),
    os.path.join(OSGEO4W_ROOT, 'apps', 'Qt5', 'bin'),
    os.path.join(OSGEO4W_ROOT, 'apps', 'Python312'),
    os.path.join(OSGEO4W_ROOT, 'apps', 'Python312', 'Scripts'),
    os.environ.get('PATH', '')
])

# Set Python paths
os.environ['PYTHONHOME'] = os.path.join(OSGEO4W_ROOT, 'apps', 'Python312')
sys.path.insert(0, os.path.join(OSGEO4W_ROOT, 'apps', 'qgis', 'python'))
sys.path.insert(0, os.path.join(OSGEO4W_ROOT, 'apps', 'qgis', 'python', 'plugins'))

# Set QGIS-specific environment variables
os.environ['QGIS_PREFIX_PATH'] = os.path.join(OSGEO4W_ROOT, 'apps', 'qgis')
os.environ['QT_PLUGIN_PATH'] = os.pathsep.join([
    os.path.join(OSGEO4W_ROOT, 'apps', 'Qt5', 'plugins'),
    os.path.join(OSGEO4W_ROOT, 'apps', 'qgis', 'qtplugins'),
])
os.environ['GDAL_DATA'] = os.path.join(OSGEO4W_ROOT, 'share', 'gdal')
os.environ['PROJ_LIB'] = os.path.join(OSGEO4W_ROOT, 'share', 'proj')

# Suppress warnings
os.environ['QT_LOGGING_RULES'] = '*.debug=false;qt.qpa.*=false'
os.environ['QT_ASSUME_STDERR_HAS_CONSOLE'] = '1'

# Python settings for MCP
os.environ['PYTHONUNBUFFERED'] = '1'
os.environ['PYTHONIOENCODING'] = 'utf-8'

# Now import and run the actual MCP server
if __name__ == "__main__":
    # Import the server module
    script_dir = os.path.dirname(os.path.abspath(__file__))
    server_path = os.path.join(script_dir, 'QGIS_MCP_Server.py')
    
    # Execute the server script with proper encoding
    with open(server_path, encoding='utf-8') as f:
        code = compile(f.read(), server_path, 'exec')
        exec(code)