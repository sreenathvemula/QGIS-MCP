# QGIS-MCP
A Model Context Protocol (MCP) server implementation for QGIS Desktop. This project enables AI assistants (like Claude Desktop) to interact directly with QGIS to perform spatial analysis, manage map projects, and automate GIS workflows using the PyQGIS API.

QGIS MCP Server
This project provides a Model Context Protocol (MCP) server for QGIS Desktop, enabling bidirectional communication between AI assistants and QGIS. It allows an AI to manage GIS projects, manipulate layers, run processing algorithms, and render maps.

Prerequisites
QGIS Version: Designed for QGIS 3.40.3.
Operating System: Windows (configured for standard OSGeo4W installation paths).
Python: Uses Python 3.12, which is bundled with the QGIS installation.

Features
The server provides a suite of tools that allow an AI to interact with QGIS functionality:
Project Management: Create new projects, open existing .qgz/.qgs files, save projects, and set Coordinate Reference Systems (CRS).
Layer Management: Add vector or raster layers, remove layers, rename them, and adjust visibility or opacity.
Spatial Analysis: Retrieve layer metadata (fields, CRS, feature counts), sample feature attributes, and calculate total areas.
Processing Algorithms: List and execute any QGIS native processing algorithm (e.g., buffer, dissolve).
Map Visualization: Zoom to specific layers and render the current map view to high-resolution image files.
Custom Execution: Execute arbitrary PyQGIS code for specialized tasks.

Setup and Installation
1. Configure Paths
The launcher script is pre-configured for a default QGIS 3.40.3 installation path. If your installation directory is different, update the OSGEO4W_ROOT variable in qgis_mcp_launcher.py:
Python
OSGEO4W_ROOT = r"C:\Your\Custom\Path\To\QGIS"
2. Required Libraries
The scripts utilize the internal QGIS Python environment. Ensure the following are available (standard in QGIS):
PyQt5: Used for map rendering and core Qt functionality.
qgis.core & qgis.analysis: Required for GIS operations and processing.

How to Run
Manual Launch
Run the launcher script using the Python executable. It will automatically set the necessary environment variables (like PATH, PYTHONHOME, and QT_PLUGIN_PATH) and start the server:
Bash
python qgis_mcp_launcher.py
Integration with AI (e.g., Claude Desktop)
Add the server to your MCP configuration file by pointing to the launcher script:
JSON
{
  "mcpServers": {
    "qgis-spatial": {
      "command": "C:/path/to/python",
      "args": ["C:/path/to/qgis_mcp_launcher.py"]
    }
  }
}

File Overview
qgis_mcp_launcher.py: A wrapper that bootstraps the QGIS environment by setting critical Windows paths and environment variables before executing the server.
QGIS_MCP_Server.py: The core MCP implementation that initializes the QgsApplication, handles JSON-RPC 2.0 requests, and executes PyQGIS commands.
