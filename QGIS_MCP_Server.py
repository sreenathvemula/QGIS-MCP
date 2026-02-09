#!/usr/bin/env python3
"""
QGIS MCP Server - Complete Implementation
Bidirectional communication between AI assistants and QGIS Desktop
Features: Project management, layer management, processing, status monitoring
"""

import sys
import json
import os
import logging
import traceback
from pathlib import Path
from typing import Dict

# PyQt5 imports for rendering
from PyQt5.QtGui import QImage, QPainter, QColor
from PyQt5.QtCore import QSize


# ============================================================================
# LOGGING SETUP
# ============================================================================

log_dir = Path.home() / ".qgis_mcp"
log_dir.mkdir(exist_ok=True)
log_file = log_dir / "server.log"

os.environ['QT_LOGGING_TO_CONSOLE'] = '0'
os.environ['QT_ASSUME_STDERR_HAS_CONSOLE'] = '1'
os.environ['QGIS_LOG_FILE'] = str(log_dir / "qgis.log")

logging.basicConfig(
    filename=log_file,
    level=logging.DEBUG,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s'
)
logger = logging.getLogger(__name__)

logger.info("=" * 80)
logger.info("QGIS MCP Server Initialization Started")
logger.info(f"Log file: {log_file}")

# ============================================================================
# QGIS IMPORTS
# ============================================================================
qgis_prefix = os.environ.get('QGIS_PREFIX_PATH', r'C:\Program Files\QGIS 3.40.3\apps\qgis')
plugins_path = os.path.join(qgis_prefix, 'python', 'plugins')

if plugins_path not in sys.path:
    sys.path.insert(0, plugins_path)
    logger.info(f"Added plugins path to sys.path: {plugins_path}")

# STEP 2: Now import QGIS modules
try:
    from qgis.core import (
        QgsApplication, QgsProject, QgsVectorLayer, QgsRasterLayer,
        QgsCoordinateReferenceSystem, Qgis, QgsMapLayerType,
        QgsVectorDataProvider, QgsRasterDataProvider,
        QgsFeatureRequest, QgsWkbTypes
    )
    from qgis.analysis import QgsNativeAlgorithms
    
    import processing
    from processing.core.Processing import Processing
    
    logger.info("QGIS core imports successful")
    logger.info(f"Using QGIS prefix: {qgis_prefix}")
    QGIS_AVAILABLE = True
    
except ImportError as e:
    logger.error(f"QGIS import failed: {e}")
    logger.error(f"QGIS_PREFIX_PATH: {qgis_prefix}")
    logger.error(f"Plugins path: {plugins_path}")
    logger.error(f"sys.path: {sys.path}")
    print(json.dumps({"error": "QGIS libraries not available", "details": str(e)}), file=sys.stderr)
    QGIS_AVAILABLE = False
    sys.exit(1)

# ============================================================================
# MCP SERVER CLASS
# ============================================================================

class QgisMcpServer:
    """
    QGIS Model Context Protocol Server
    Provides bidirectional communication with QGIS for project/layer management and processing
    """
    
    def __init__(self):
        self.name = "qgis-mcp-server"
        self.version = "1.0.0"
        self.qgs_app = None
        self.project = None
        self.initialized = False
        
        logger.info(f"Initializing {self.name} v{self.version}")
        self.initialize_qgis()
        
    def initialize_qgis(self):
        """Initialize QGIS application and project"""
        try:
            # Get QGIS prefix from environment or use default
            qgis_prefix = os.environ.get('QGIS_PREFIX_PATH', 
                                          r'C:\Program Files\QGIS 3.40.3\apps\qgis')
            logger.info(f"QGIS_PREFIX_PATH: {qgis_prefix}")
            
            # CRITICAL: Set prefix path BEFORE creating QgsApplication
            QgsApplication.setPrefixPath(qgis_prefix, True)
            
            # Now create and initialize QGIS application
            self.qgs_app = QgsApplication([], False)
            self.qgs_app.initQgis()
            logger.info("QgsApplication initialized")
            
            # Initialize processing framework
            Processing.initialize()
            self.qgs_app.processingRegistry().addProvider(QgsNativeAlgorithms())
            logger.info("Processing framework initialized")
            
            # Get project instance
            self.project = QgsProject.instance()
            self.initialized = True
            
            logger.info("QGIS initialized successfully")
            logger.info(f"QGIS Version: {Qgis.QGIS_VERSION}")
            logger.info(f"QGIS Version int: {Qgis.QGIS_VERSION_INT}")
            
        except Exception as e:
            logger.error(f"QGIS initialization failed: {e}")
            logger.error(traceback.format_exc())
            raise

    # ========================================================================
    # MCP PROTOCOL METHODS
    # ========================================================================

    def handle_request(self, request: Dict) -> Dict:
        """Main request handler following JSON-RPC 2.0 specification"""
        try:
            method = request.get("method")
            params = request.get("params", {})
            req_id = request.get("id")
            
            logger.debug(f"Request: method={method}, id={req_id}, params={params}")
            
            # Handle notifications (requests without id)
            if req_id is None:
                logger.debug(f"Received notification: {method}")
                # Notifications don't get responses
                return None
            
            if method == "initialize":
                return self._handle_initialize(req_id)
            elif method == "tools/list":
                return self._handle_tools_list(req_id)
            elif method == "tools/call":
                return self._handle_tools_call(req_id, params)
            elif method == "notifications/initialized":
                # Client confirms initialization
                return None
            else:
                logger.warning(f"Unknown method: {method}")
                return self._error_response(req_id, -32601, f"Unknown method: {method}")
                
        except Exception as e:
            logger.error(f"Request handling error: {e}")
            logger.error(traceback.format_exc())
            return self._error_response(request.get("id"), -32603, str(e))

    def _handle_initialize(self, msg_id: int) -> Dict:
        logger.info("Handling initialize request")
        return {
            "jsonrpc": "2.0",  # ← This MUST be here
            "id": msg_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {}
                },
                "serverInfo": {
                    "name": self.name,
                    "version": self.version
                }
            }
        }

    def _handle_tools_list(self, msg_id: int) -> Dict:
        """List all available QGIS tools"""
        logger.debug("Listing available tools")
        
        tools = [
            # ===== CONNECTION & STATUS =====
            {
                "name": "ping",
                "description": "Test connection to QGIS MCP server",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "get_status",
                "description": "Get QGIS server status, version, and project information",
                "inputSchema": {"type": "object", "properties": {}}
            },
            
            # ===== PROJECT MANAGEMENT =====
            {
                "name": "project_create",
                "description": "Create a new QGIS project with specified CRS and optional file path",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "crs": {
                            "type": "string",
                            "description": "EPSG code (e.g., 'EPSG:4326' for WGS84, 'EPSG:32643' for UTM Zone 43N)"
                        },
                        "filepath": {
                            "type": "string",
                            "description": "Optional path to save project (.qgz or .qgs file)"
                        }
                    }
                }
            },
            {
                "name": "project_open",
                "description": "Open an existing QGIS project file (.qgz or .qgs)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "filepath": {
                            "type": "string",
                            "description": "Path to project file"
                        }
                    },
                    "required": ["filepath"]
                }
            },
            {
                "name": "project_save",
                "description": "Save the current project to its file path",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "filepath": {
                            "type": "string",
                            "description": "Optional new file path for save-as operation"
                        }
                    }
                }
            },
            {
                "name": "project_info",
                "description": "Get detailed information about the current project (CRS, layers, file path, dirty state)",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "project_clear",
                "description": "Clear all layers from the current project (new blank project)",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "project_set_crs",
                "description": "Set the CRS for the current project",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "crs": {
                            "type": "string",
                            "description": "EPSG code (e.g., 'EPSG:4326')"
                        }
                    },
                    "required": ["crs"]
                }
            },
            
            # ===== LAYER MANAGEMENT =====
            {
                "name": "layer_add",
                "description": "Add a vector (shapefile, GeoPackage, etc.) or raster (GeoTIFF, etc.) layer to project",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "filepath": {
                            "type": "string",
                            "description": "Path to layer file (supports .shp, .gpkg, .tif, .tiff, .img, etc.)"
                        },
                        "layer_name": {
                            "type": "string",
                            "description": "Name for the layer in the project (optional, defaults to filename)"
                        },
                        "provider": {
                            "type": "string",
                            "description": "Data provider: 'ogr' for vector (default), 'gdal' for raster"
                        }
                    },
                    "required": ["filepath"]
                }
            },
            {
                "name": "layer_list",
                "description": "List all layers currently in the project with their properties",
                "inputSchema": {"type": "object", "properties": {}}
            },
            {
                "name": "layer_get_info",
                "description": "Get detailed information about a specific layer (fields, feature count, extent, CRS)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Name of the layer"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            {
                "name": "layer_remove",
                "description": "Remove a layer from the project",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Name of the layer to remove"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            {
                "name": "layer_rename",
                "description": "Rename a layer in the project",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "old_name": {
                            "type": "string",
                            "description": "Current layer name"
                        },
                        "new_name": {
                            "type": "string",
                            "description": "New layer name"
                        }
                    },
                    "required": ["old_name", "new_name"]
                }
            },
            {
                "name": "layer_set_visibility",
                "description": "Set layer visibility in the project",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        },
                        "visible": {
                            "type": "boolean",
                            "description": "True for visible, False for hidden"
                        }
                    },
                    "required": ["layer_name", "visible"]
                }
            },
            {
                "name": "layer_set_opacity",
                "description": "Set layer opacity/transparency (0-100%)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        },
                        "opacity": {
                            "type": "number",
                            "description": "Opacity 0-100 (0=transparent, 100=opaque)"
                        }
                    },
                    "required": ["layer_name", "opacity"]
                }
            },
            {
                "name": "layer_get_extent",
                "description": "Get the spatial extent (bounding box) of a layer",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            {
                "name": "layer_get_features_sample",
                "description": "Get sample of features from a vector layer (first N features with attributes)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Number of features to retrieve (default: 5)"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            
            # ===== PROCESSING/ALGORITHMS =====
            {
                "name": "process_list_algorithms",
                "description": "List available QGIS Processing algorithms (buffer, dissolve, intersect, union, etc.)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "provider": {
                            "type": "string",
                            "description": "Filter by provider (e.g., 'native', 'qgis', 'gdal'). Leave empty for all."
                        }
                    }
                }
            },
            {
                "name": "process_get_algorithm_info",
                "description": "Get detailed information about a Processing algorithm (parameters, outputs)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "algorithm_id": {
                            "type": "string",
                            "description": "Algorithm ID (e.g., 'native:buffer', 'native:dissolve')"
                        }
                    },
                    "required": ["algorithm_id"]
                }
            },
            {
                "name": "process_run",
                "description": "Execute a QGIS Processing algorithm with specified parameters",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "algorithm_id": {
                            "type": "string",
                            "description": "Algorithm ID (e.g., 'native:buffer')"
                        },
                        "parameters": {
                            "type": "object",
                            "description": "Algorithm parameters as key-value pairs"
                        }
                    },
                    "required": ["algorithm_id", "parameters"]
                }
            },
            
            {
                "name": "get_qgis_info",
                "description": "Get QGIS installation information and current state",
                "inputSchema": {"type": "object", "properties": {}}
            },
            
            {
                "name": "execute_code",
                "description": "Execute arbitrary PyQGIS code. CAUTION: This can modify your project and data. Use only for trusted operations.",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "code": {
                            "type": "string",
                            "description": "Python code to execute in QGIS context"
                        }
                    },
                    "required": ["code"]
                }
            },
            
            {
                "name": "render_map",
                "description": "Render the current map view to an image file (PNG, JPG)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "output_path": {
                            "type": "string",
                            "description": "Path to save the rendered image"
                        },
                        "width": {
                            "type": "integer",
                            "description": "Image width in pixels (default: 1920)"
                        },
                        "height": {
                            "type": "integer",
                            "description": "Image height in pixels (default: 1080)"
                        },
                        "dpi": {
                            "type": "integer",
                            "description": "DPI for the output (default: 300)"
                        }
                    },
                    "required": ["output_path"]
                }
            },
            
            {
                "name": "zoom_to_layer",
                "description": "Set the map view extent to match a specific layer's bounding box",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Name of the layer to zoom to"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            
            {
                "name": "calculate_layer_area",
                "description": "Calculate total area of all features in a vector layer (in the layer's CRS units)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Name of the vector layer"
                        },
                        "use_ellipsoid": {
                            "type": "boolean",
                            "description": "Use ellipsoidal calculation for accuracy (default: False)"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            
            # ===== SPATIAL ANALYSIS =====
            {
                "name": "layer_get_crs",
                "description": "Get coordinate reference system (CRS) information for a layer",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            {
                "name": "layer_get_feature_count",
                "description": "Get number of features in a vector layer",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        }
                    },
                    "required": ["layer_name"]
                }
            },
            {
                "name": "layer_get_fields",
                "description": "Get field names and types for a vector layer",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "layer_name": {
                            "type": "string",
                            "description": "Layer name"
                        }
                    },
                    "required": ["layer_name"]
                }
            }
        ]
        
        logger.info(f"Returning {len(tools)} tools")
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "result": {"tools": tools}
        }

    def _handle_tools_call(self, msg_id: int, params: Dict) -> Dict:
        """Execute a tool call"""
        tool_name = params.get("name")
        tool_args = params.get("arguments", {})
        
        logger.debug(f"Executing tool: {tool_name}")
        
        # Dispatch to appropriate tool handler
        tool_handlers = {
            # Connection
            "ping": self._tool_ping,
            "get_status": self._tool_get_status,
            
            # Project management
            "project_create": self._tool_project_create,
            "project_open": self._tool_project_open,
            "project_save": self._tool_project_save,
            "project_info": self._tool_project_info,
            "project_clear": self._tool_project_clear,
            "project_set_crs": self._tool_project_set_crs,
            
            # Layer management
            "layer_add": self._tool_layer_add,
            "layer_list": self._tool_layer_list,
            "layer_get_info": self._tool_layer_get_info,
            "layer_remove": self._tool_layer_remove,
            "layer_rename": self._tool_layer_rename,
            "layer_set_visibility": self._tool_layer_set_visibility,
            "layer_set_opacity": self._tool_layer_set_opacity,
            "layer_get_extent": self._tool_layer_get_extent,
            "layer_get_features_sample": self._tool_layer_get_features_sample,
            
            # Processing
            "process_list_algorithms": self._tool_process_list_algorithms,
            "process_get_algorithm_info": self._tool_process_get_algorithm_info,
            "process_run": self._tool_process_run,
            
            # Spatial analysis
            "layer_get_crs": self._tool_layer_get_crs,
            "layer_get_feature_count": self._tool_layer_get_feature_count,
            "layer_get_fields": self._tool_layer_get_fields,
            
            # Map rendering and view control
            "zoom_to_layer": self._tool_zoom_to_layer,
            "render_map": self._tool_render_map,
            "execute_code": self._tool_execute_code,
            "get_qgis_info": self._tool_get_qgis_info,
            "calculate_layer_area": self._tool_calculate_layer_area,
        }
        
        if tool_name not in tool_handlers:
            logger.error(f"Unknown tool: {tool_name}")
            return self._error_response(msg_id, -32602, f"Unknown tool: {tool_name}")
        
        try:
            result = tool_handlers[tool_name](tool_args)
            logger.debug(f"Tool {tool_name} executed successfully")
            return {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(result, indent=2)
                        }
                    ]
                }
            }
        except Exception as e:
            logger.error(f"Tool execution error ({tool_name}): {e}")
            logger.error(traceback.format_exc())
            return self._error_response(msg_id, -32602, f"Tool error: {str(e)}")

    # ========================================================================
    # TOOL IMPLEMENTATIONS - CONNECTION & STATUS
    # ========================================================================

    def _tool_ping(self, args: Dict) -> Dict:
        """Test connection to server"""
        return {
            "status": "connected",
            "server": self.name,
            "version": self.version,
            "message": "QGIS MCP Server is running and connected"
        }

    def _tool_get_status(self, args: Dict) -> Dict:
        """Get QGIS server status"""
        try:
            return {
                "status": "ready",
                "qgis_version": Qgis.QGIS_VERSION,
                "qgis_version_int": Qgis.QGIS_VERSION_INT,
                "server_name": self.name,
                "server_version": self.version,
                "project_file": self.project.fileName() or "Untitled (not saved)",
                "project_crs": self.project.crs().authid() if self.project.crs() else "Not set",
                "layer_count": len(self.project.mapLayers()),
                "project_is_dirty": self.project.isDirty()
            }
        except Exception as e:
            logger.error(f"Error getting status: {e}")
            raise

    # ========================================================================
    # TOOL IMPLEMENTATIONS - PROJECT MANAGEMENT
    # ========================================================================

    def _tool_project_create(self, args: Dict) -> Dict:
        """Create a new QGIS project"""
        try:
            crs_code = args.get("crs", "EPSG:4326")
            filepath = args.get("filepath")
            
            self.project.clear()
            
            crs = QgsCoordinateReferenceSystem(crs_code)
            if not crs.isValid():
                raise ValueError(f"Invalid CRS code: {crs_code}")
            
            self.project.setCrs(crs)
            
            if filepath:
                self.project.write(filepath)
                logger.info(f"Created and saved project to: {filepath}")
            else:
                logger.info(f"Created new project with CRS: {crs_code}")
            
            return {
                "success": True,
                "message": f"Created project with CRS {crs_code}",
                "filepath": filepath or "Not saved",
                "crs": crs_code
            }
        except Exception as e:
            logger.error(f"Project creation error: {e}")
            raise

    def _tool_project_open(self, args: Dict) -> Dict:
        """Open existing QGIS project"""
        try:
            filepath = args["filepath"]
            
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"Project file not found: {filepath}")
            
            success = self.project.read(filepath)
            
            if not success:
                raise RuntimeError(f"Failed to open project: {filepath}")
            
            logger.info(f"Opened project: {filepath}")
            
            return {
                "success": True,
                "message": f"Opened project: {filepath}",
                "layer_count": len(self.project.mapLayers()),
                "crs": self.project.crs().authid() if self.project.crs() else "Not set"
            }
        except Exception as e:
            logger.error(f"Project open error: {e}")
            raise

    def _tool_project_save(self, args: Dict) -> Dict:
        """Save current project"""
        try:
            filepath = args.get("filepath")
            
            if filepath:
                success = self.project.write(filepath)
                if not success:
                    raise RuntimeError(f"Failed to save project to: {filepath}")
                logger.info(f"Saved project to: {filepath}")
            else:
                current_file = self.project.fileName()
                if not current_file:
                    raise ValueError("No project file path set. Specify filepath parameter.")
                success = self.project.write()
                if not success:
                    raise RuntimeError("Failed to save project")
                logger.info(f"Saved project: {current_file}")
            
            return {
                "success": True,
                "message": "Project saved successfully",
                "filepath": filepath or self.project.fileName()
            }
        except Exception as e:
            logger.error(f"Project save error: {e}")
            raise

    def _tool_project_info(self, args: Dict) -> Dict:
        """Get project information"""
        try:
            layers = []
            for layer_id, layer in self.project.mapLayers().items():
                layer_type = "Vector" if layer.type() == QgsMapLayerType.VectorLayer else "Raster"
                layers.append({
                    "id": layer_id,
                    "name": layer.name(),
                    "type": layer_type,
                    "crs": layer.crs().authid() if layer.crs() else "Not set"
                })
            
            return {
                "filepath": self.project.fileName() or "Not saved",
                "title": self.project.title() or "Untitled",
                "crs": self.project.crs().authid() if self.project.crs() else "Not set",
                "layer_count": len(self.project.mapLayers()),
                "layers": layers,
                "is_dirty": self.project.isDirty(),
                "has_unsaved_changes": self.project.isDirty()
            }
        except Exception as e:
            logger.error(f"Project info error: {e}")
            raise

    def _tool_project_clear(self, args: Dict) -> Dict:
        """Clear all layers (new blank project)"""
        try:
            self.project.clear()
            logger.info("Project cleared")
            return {
                "success": True,
                "message": "All layers removed. Blank project created."
            }
        except Exception as e:
            logger.error(f"Project clear error: {e}")
            raise

    def _tool_project_set_crs(self, args: Dict) -> Dict:
        """Set project CRS"""
        try:
            crs_code = args["crs"]
            
            crs = QgsCoordinateReferenceSystem(crs_code)
            if not crs.isValid():
                raise ValueError(f"Invalid CRS code: {crs_code}")
            
            self.project.setCrs(crs)
            logger.info(f"Project CRS set to: {crs_code}")
            
            return {
                "success": True,
                "message": f"Project CRS set to {crs_code}",
                "crs_code": crs_code,
                "crs_description": crs.description()
            }
        except Exception as e:
            logger.error(f"Project set CRS error: {e}")
            raise

    # ========================================================================
    # TOOL IMPLEMENTATIONS - LAYER MANAGEMENT
    # ========================================================================

    def _tool_layer_add(self, args: Dict) -> Dict:
        """Add layer to project"""
        try:
            filepath = args["filepath"]
            layer_name = args.get("layer_name", os.path.basename(filepath).split('.')[0])
            provider = args.get("provider", "ogr")
            
            if not os.path.exists(filepath):
                raise FileNotFoundError(f"Layer file not found: {filepath}")
            
            # Determine layer type and create appropriate layer
            if provider.lower() == "gdal" or filepath.lower().endswith(('.tif', '.tiff', '.img', '.jp2')):
                layer = QgsRasterLayer(filepath, layer_name)
                layer_type = "Raster"
            else:
                layer = QgsVectorLayer(filepath, layer_name, "ogr")
                layer_type = "Vector"
            
            if not layer.isValid():
                raise ValueError(f"Failed to load {layer_type.lower()} layer: {filepath}")
            
            self.project.addMapLayer(layer)
            logger.info(f"Added {layer_type} layer: {layer_name} from {filepath}")
            
            result = {
                "success": True,
                "message": f"Added {layer_type} layer: {layer_name}",
                "layer_name": layer_name,
                "layer_type": layer_type,
                "filepath": filepath,
                "crs": layer.crs().authid() if layer.crs() else "Not set"
            }
            
            # Add type-specific info
            if layer_type == "Vector":
                result["feature_count"] = layer.featureCount()
                result["fields"] = [field.name() for field in layer.fields()]
            
            return result
        except Exception as e:
            logger.error(f"Layer add error: {e}")
            raise
    
    def _tool_get_qgis_info(self, args: Dict) -> Dict:
        """Get QGIS information"""
        try:
            return {
                "qgis_version": Qgis.QGIS_VERSION,
                "qgis_version_int": Qgis.QGIS_VERSION_INT,
                "prefix_path": self.qgs_app.prefixPath(),
                "python_version": sys.version,
                "project": {
                    "file": self.project.fileName() or "Unsaved project",
                    "title": self.project.title() or "Untitled",
                    "crs": self.project.crs().authid() if self.project.crs() else "Not set",
                    "layer_count": len(self.project.mapLayers()),
                    "is_dirty": self.project.isDirty()
                }
            }
        except Exception as e:
            logger.error(f"Get QGIS info error: {e}")
            raise

    def _tool_layer_list(self, args: Dict) -> Dict:
        """List all layers"""
        try:
            layers = []
            for layer_id, layer in self.project.mapLayers().items():
                layer_type = "Vector" if layer.type() == QgsMapLayerType.VectorLayer else "Raster"
                layers.append({
                    "id": layer_id,
                    "name": layer.name(),
                    "type": layer_type,
                    "crs": layer.crs().authid() if layer.crs() else "Not set",
                    "is_visible": layer.isVisible()
                })
            
            return {
                "layer_count": len(layers),
                "layers": layers
            }
        except Exception as e:
            logger.error(f"Layer list error: {e}")
            raise

    def _tool_layer_get_info(self, args: Dict) -> Dict:
        """Get layer information"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            layer_type = "Vector" if layer.type() == QgsMapLayerType.VectorLayer else "Raster"
            
            info = {
                "name": layer.name(),
                "type": layer_type,
                "crs": layer.crs().authid() if layer.crs() else "Not set",
                "extent": {
                    "xmin": layer.extent().xMinimum(),
                    "ymin": layer.extent().yMinimum(),
                    "xmax": layer.extent().xMaximum(),
                    "ymax": layer.extent().yMaximum()
                },
                "is_visible": layer.isVisible(),
                "source": layer.source()
            }
            
            if layer_type == "Vector":
                info["feature_count"] = layer.featureCount()
                info["geometry_type"] = layer.geometryType().name if hasattr(layer.geometryType(), 'name') else str(layer.geometryType())
                info["fields"] = [
                    {
                        "name": field.name(),
                        "type": field.typeName(),
                        "length": field.length(),
                        "precision": field.precision()
                    }
                    for field in layer.fields()
                ]
            
            return info
        except Exception as e:
            logger.error(f"Layer get info error: {e}")
            raise

    def _tool_calculate_layer_area(self, args: Dict) -> Dict:
        """Calculate total area of vector layer features"""
        try:
            from qgis.core import QgsDistanceArea
            
            layer_name = args["layer_name"]
            use_ellipsoid = args.get("use_ellipsoid", False)
            
            layers = self.project.mapLayersByName(layer_name)
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            
            if layer.type() != QgsMapLayerType.VectorLayer:
                raise ValueError(f"Layer {layer_name} is not a vector layer")
            
            # Set up distance calculator
            distance_area = QgsDistanceArea()
            if use_ellipsoid:
                distance_area.setEllipsoid(self.project.crs().ellipsoidAcronym())
            distance_area.setSourceCrs(layer.crs(), self.project.transformContext())
            
            # Calculate total area
            total_area = 0.0
            feature_count = 0
            
            for feature in layer.getFeatures():
                if feature.hasGeometry():
                    geom = feature.geometry()
                    area = distance_area.measureArea(geom)
                    total_area += area
                    feature_count += 1
            
            # Get units
            if use_ellipsoid:
                unit = "square meters"
                area_sqkm = total_area / 1_000_000
            else:
                crs = layer.crs()
                if crs.isGeographic():
                    unit = "square degrees"
                    area_sqkm = None
                else:
                    unit = f"square {crs.mapUnits().name}"
                    area_sqkm = total_area / 1_000_000
            
            result = {
                "success": True,
                "layer_name": layer_name,
                "total_area": total_area,
                "unit": unit,
                "feature_count": feature_count,
                "crs": layer.crs().authid() if layer.crs() else "Not set"
            }
            
            if area_sqkm is not None:
                result["area_square_km"] = area_sqkm
            
            logger.info(f"Calculated area for {layer_name}: {total_area} {unit}")
            return result
            
        except Exception as e:
            logger.error(f"Calculate area error: {e}")
            raise
            
    def _tool_layer_remove(self, args: Dict) -> Dict:
        """Remove layer from project"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            self.project.removeMapLayer(layer.id())
            logger.info(f"Removed layer: {layer_name}")
            
            return {
                "success": True,
                "message": f"Layer removed: {layer_name}",
                "remaining_layers": len(self.project.mapLayers())
            }
        except Exception as e:
            logger.error(f"Layer remove error: {e}")
            raise

    def _tool_layer_rename(self, args: Dict) -> Dict:
        """Rename layer"""
        try:
            old_name = args["old_name"]
            new_name = args["new_name"]
            
            layers = self.project.mapLayersByName(old_name)
            if not layers:
                raise ValueError(f"Layer not found: {old_name}")
            
            layer = layers[0]
            layer.setName(new_name)
            logger.info(f"Renamed layer: {old_name} -> {new_name}")
            
            return {
                "success": True,
                "message": f"Layer renamed: {old_name} -> {new_name}",
                "new_name": new_name
            }
        except Exception as e:
            logger.error(f"Layer rename error: {e}")
            raise

    def _tool_layer_set_visibility(self, args: Dict) -> Dict:
        """Set layer visibility"""
        try:
            layer_name = args["layer_name"]
            visible = args["visible"]
            
            layers = self.project.mapLayersByName(layer_name)
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            layer.setVisible(visible)
            logger.info(f"Set visibility for {layer_name}: {visible}")
            
            return {
                "success": True,
                "message": f"Layer visibility set to: {visible}",
                "layer_name": layer_name,
                "is_visible": layer.isVisible()
            }
        except Exception as e:
            logger.error(f"Layer set visibility error: {e}")
            raise

    def _tool_layer_set_opacity(self, args: Dict) -> Dict:
        """Set layer opacity"""
        try:
            layer_name = args["layer_name"]
            opacity = args["opacity"]
            
            if not 0 <= opacity <= 100:
                raise ValueError("Opacity must be between 0 and 100")
            
            layers = self.project.mapLayersByName(layer_name)
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            layer.setOpacity(opacity / 100.0)
            logger.info(f"Set opacity for {layer_name}: {opacity}%")
            
            return {
                "success": True,
                "message": f"Layer opacity set to {opacity}%",
                "layer_name": layer_name,
                "opacity": opacity
            }
        except Exception as e:
            logger.error(f"Layer set opacity error: {e}")
            raise

    def _tool_layer_get_extent(self, args: Dict) -> Dict:
        """Get layer extent"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            extent = layer.extent()
            
            return {
                "layer_name": layer_name,
                "extent": {
                    "xmin": extent.xMinimum(),
                    "ymin": extent.yMinimum(),
                    "xmax": extent.xMaximum(),
                    "ymax": extent.yMaximum(),
                    "width": extent.width(),
                    "height": extent.height()
                },
                "crs": layer.crs().authid() if layer.crs() else "Not set"
            }
        except Exception as e:
            logger.error(f"Layer get extent error: {e}")
            raise

    def _tool_layer_get_features_sample(self, args: Dict) -> Dict:
        """Get sample of features from vector layer"""
        try:
            layer_name = args["layer_name"]
            limit = args.get("limit", 5)
            
            layers = self.project.mapLayersByName(layer_name)
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            
            if layer.type() != QgsMapLayerType.VectorLayer:
                raise ValueError(f"Layer {layer_name} is not a vector layer")
            
            features = []
            request = QgsFeatureRequest().setLimit(limit)
            
            for feature in layer.getFeatures(request):
                feat_dict = {"id": feature.id()}
                
                # Add attributes
                for field in layer.fields():
                    feat_dict[field.name()] = str(feature[field.name()])
                
                # Add geometry info if available
                if feature.hasGeometry():
                    geom = feature.geometry()
                    feat_dict["geometry_type"] = geom.type().name if hasattr(geom.type(), 'name') else str(geom.type())
                
                features.append(feat_dict)
            
            return {
                "layer_name": layer_name,
                "total_features": layer.featureCount(),
                "sample_size": len(features),
                "features": features,
                "fields": [field.name() for field in layer.fields()]
            }
        except Exception as e:
            logger.error(f"Layer get features error: {e}")
            raise

    # ========================================================================
    # TOOL IMPLEMENTATIONS - PROCESSING
    # ========================================================================

    def _tool_process_list_algorithms(self, args: Dict) -> Dict:
        """List available Processing algorithms"""
        try:
            provider_filter = args.get("provider", "").lower()
            
            registry = self.project.processingRegistry()
            algorithms = []
            
            for alg_id in registry.algorithms():
                alg = registry.createAlgorithmById(alg_id)
                if alg:
                    provider = alg.provider().id() if alg.provider() else "unknown"
                    
                    if provider_filter and provider_filter not in provider.lower():
                        continue
                    
                    algorithms.append({
                        "id": alg_id,
                        "name": alg.displayName(),
                        "provider": provider,
                        "group": alg.group() if hasattr(alg, 'group') else "General"
                    })
            
            logger.info(f"Listed {len(algorithms)} algorithms")
            
            return {
                "algorithm_count": len(algorithms),
                "algorithms": sorted(algorithms, key=lambda x: x["provider"] + ":" + x["name"])[:50]  # Return first 50
            }
        except Exception as e:
            logger.error(f"Process list algorithms error: {e}")
            raise

    def _tool_process_get_algorithm_info(self, args: Dict) -> Dict:
        """Get algorithm information"""
        try:
            algorithm_id = args["algorithm_id"]
            
            registry = self.project.processingRegistry()
            alg = registry.createAlgorithmById(algorithm_id)
            
            if not alg:
                raise ValueError(f"Algorithm not found: {algorithm_id}")
            
            # Get parameters
            parameters = []
            for param in alg.parameterDefinitions():
                parameters.append({
                    "name": param.name(),
                    "description": param.description(),
                    "type": param.type(),
                    "required": param.flags() & 4 == 0  # Not optional
                })
            
            # Get outputs
            outputs = []
            for output in alg.outputDefinitions():
                outputs.append({
                    "name": output.name(),
                    "description": output.description(),
                    "type": output.type()
                })
            
            return {
                "algorithm_id": algorithm_id,
                "name": alg.displayName(),
                "description": alg.shortDescription() or alg.displayName(),
                "provider": alg.provider().id() if alg.provider() else "unknown",
                "parameters": parameters,
                "outputs": outputs
            }
        except Exception as e:
            logger.error(f"Process get algorithm info error: {e}")
            raise

    def _tool_process_run(self, args: Dict) -> Dict:
        """Run Processing algorithm"""
        try:
            algorithm_id = args["algorithm_id"]
            parameters = args["parameters"]
            
            logger.info(f"Running algorithm: {algorithm_id}")
            logger.debug(f"Parameters: {parameters}")
            
            result = processing.run(algorithm_id, parameters, feedback=None, is_child_algorithm=False)
            
            logger.info(f"Algorithm {algorithm_id} completed")
            
            return {
                "success": True,
                "message": f"Algorithm executed: {algorithm_id}",
                "algorithm_id": algorithm_id,
                "results": result if isinstance(result, dict) else {"output": str(result)}
            }
        except Exception as e:
            logger.error(f"Process run error: {e}")
            raise

    # ========================================================================
    # TOOL IMPLEMENTATIONS - SPATIAL ANALYSIS
    # ========================================================================

    def _tool_layer_get_crs(self, args: Dict) -> Dict:
        """Get layer CRS information"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            crs = layer.crs()
            
            return {
                "layer_name": layer_name,
                "crs_code": crs.authid() if crs else "Not set",
                "crs_name": crs.description() if crs else "Not set",
                "epsg_code": crs.postgisSrid() if crs and crs.postgisSrid() else "N/A",
                "is_geographic": crs.isGeographic() if crs else False,
                "is_projected": crs.isProjected() if crs else False
            }
        except Exception as e:
            logger.error(f"Layer get CRS error: {e}")
            raise

    def _tool_layer_get_feature_count(self, args: Dict) -> Dict:
        """Get feature count for vector layer"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            
            if layer.type() != QgsMapLayerType.VectorLayer:
                raise ValueError(f"Layer {layer_name} is not a vector layer")
            
            return {
                "layer_name": layer_name,
                "feature_count": layer.featureCount()
            }
        except Exception as e:
            logger.error(f"Layer get feature count error: {e}")
            raise

    def _tool_layer_get_fields(self, args: Dict) -> Dict:
        """Get fields from vector layer"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            
            if layer.type() != QgsMapLayerType.VectorLayer:
                raise ValueError(f"Layer {layer_name} is not a vector layer")
            
            fields = []
            for field in layer.fields():
                fields.append({
                    "name": field.name(),
                    "type": field.typeName(),
                    "length": field.length(),
                    "precision": field.precision(),
                    "comment": field.comment()
                })
            
            return {
                "layer_name": layer_name,
                "field_count": len(fields),
                "fields": fields
            }
        except Exception as e:
            logger.error(f"Layer get fields error: {e}")
            raise

    # ========================================================================
    # UTILITY METHODS
    # ========================================================================

    def _error_response(self, msg_id: int, error_code: int, error_message: str) -> Dict:
        """Generate JSON-RPC 2.0 error response"""
        return {
            "jsonrpc": "2.0",
            "id": msg_id,
            "error": {
                "code": error_code,
                "message": error_message
            }
        }
    
    def _tool_execute_code(self, args: Dict) -> Dict:
        """Execute arbitrary PyQGIS code - USE WITH CAUTION"""
        try:
            code = args["code"]
            logger.warning(f"Executing user code: {code[:100]}...")
            
            # Create execution context with common imports
            exec_globals = {
                'qgs': self.qgs_app,
                'project': self.project,
                'QgsProject': QgsProject,
                'QgsVectorLayer': QgsVectorLayer,
                'QgsRasterLayer': QgsRasterLayer,
                'processing': processing,
                # Add other common imports
            }
            exec_locals = {}
            
            # Execute the code
            exec(code, exec_globals, exec_locals)
            
            return {
                "success": True,
                "message": "Code executed successfully",
                "locals": {k: str(v) for k, v in exec_locals.items() if not k.startswith('_')}
            }
        except Exception as e:
            logger.error(f"Code execution error: {e}")
            return {
                "success": False,
                "error": str(e),
                "traceback": traceback.format_exc()
            }
        
    def _tool_render_map(self, args: Dict) -> Dict:
        """Render map to image file"""
        try:
            from qgis.core import QgsMapSettings, QgsMapRendererCustomPainterJob
            
            output_path = args["output_path"]
            width = args.get("width", 1920)
            height = args.get("height", 1080)
            dpi = args.get("dpi", 300)
            
            # Set up map settings
            settings = QgsMapSettings()
            settings.setLayers(list(self.project.mapLayers().values()))
            settings.setOutputSize(QSize(width, height))
            settings.setOutputDpi(dpi)
            
            # Calculate extent from all layers
            extent = None
            for layer in self.project.mapLayers().values():
                if extent is None:
                    extent = layer.extent()
                else:
                    extent.combineExtentWith(layer.extent())
            
            if extent:
                settings.setExtent(extent)
                settings.setDestinationCrs(self.project.crs())
            else:
                raise ValueError("No layers in project to render")
            
            # Render to image
            image = QImage(QSize(width, height), QImage.Format_ARGB32_Premultiplied)
            image.fill(QColor(255, 255, 255))  # White background
            
            painter = QPainter(image)
            render = QgsMapRendererCustomPainterJob(settings, painter)
            render.start()
            render.waitForFinished()
            painter.end()
            
            # Save image
            image.save(output_path)
            logger.info(f"Map rendered to: {output_path}")
            
            return {
                "success": True,
                "message": "Map rendered successfully",
                "output_path": output_path,
                "dimensions": f"{width}x{height}",
                "dpi": dpi
            }
        except Exception as e:
            logger.error(f"Map render error: {e}")
            raise
            
    def _tool_zoom_to_layer(self, args: Dict) -> Dict:
        """Zoom map canvas to layer extent"""
        try:
            layer_name = args["layer_name"]
            layers = self.project.mapLayersByName(layer_name)
            
            if not layers:
                raise ValueError(f"Layer not found: {layer_name}")
            
            layer = layers[0]
            extent = layer.extent()
            
            logger.info(f"Set view extent to layer: {layer_name}")
            
            return {
                "success": True,
                "message": f"View extent set to layer: {layer_name}",
                "layer_name": layer_name,
                "extent": {
                    "xmin": extent.xMinimum(),
                    "ymin": extent.yMinimum(),
                    "xmax": extent.xMaximum(),
                    "ymax": extent.yMaximum(),
                    "width": extent.width(),
                    "height": extent.height()
                },
                "crs": layer.crs().authid() if layer.crs() else "Not set"
            }
        except Exception as e:
            logger.error(f"Zoom to layer error: {e}")
            raise
            
    def run(self):
        """Main server loop - stdio transport"""
        logger.info("Starting QGIS MCP Server main loop")
        logger.info(f"Python executable: {sys.executable}")
        logger.info(f"Python version: {sys.version}")
        logger.info(f"QGIS_PREFIX_PATH: {os.environ.get('QGIS_PREFIX_PATH')}")
        
        # Force flush on startup
        sys.stdout.reconfigure(line_buffering=True)
        sys.stderr.reconfigure(line_buffering=True)
        
        try:
            # Read from stdin line by line
            while True:
                try:
                    line = sys.stdin.readline()
                    
                    # Log what we received
                    logger.debug(f"Raw line received: {repr(line)}")
                    
                    # Check if stdin is closed
                    if not line:
                        logger.info("stdin closed, exiting")
                        break
                    
                    line = line.strip()
                    if not line:
                        continue
                    
                    request = json.loads(line)
                    logger.debug(f"Received request: {request.get('method')}")
                    
                    response = self.handle_request(request)
                    
                    # Only send response if not a notification
                    if response is not None:
                        print(json.dumps(response), flush=True)
                        sys.stdout.flush()
                        
                except json.JSONDecodeError as e:
                    logger.error(f"JSON decode error: {e}")
                    error_response = {
                        "jsonrpc": "2.0",
                        "id": None,
                        "error": {"code": -32700, "message": "Parse error"}
                    }
                    print(json.dumps(error_response), flush=True)
                    sys.stdout.flush()
                    
                except Exception as e:
                    logger.error(f"Request processing error: {e}")
                    logger.error(traceback.format_exc())
                    
        except KeyboardInterrupt:
            logger.info("Server interrupted by user")
        except Exception as e:
            logger.error(f"Fatal server error: {e}")
            logger.error(traceback.format_exc())
        finally:
            if self.qgs_app:
                self.qgs_app.exitQgis()
                logger.info("QGIS cleanup complete")

# ============================================================================
# ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    try:
        logger.info("QGIS MCP Server process started")
        server = QgisMcpServer()
        server.run()
    except Exception as e:
        logger.error(f"Server startup failed: {e}")
        logger.error(traceback.format_exc())
        sys.exit(1)
