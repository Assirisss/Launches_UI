"""LightRAG WebUI proxy router."""
import httpx
from fastapi import APIRouter, Request, HTTPException, Depends
from fastapi.responses import StreamingResponse
import os

from backend.app.core.dependencies import get_current_user

router = APIRouter(prefix="/lightrag", tags=["LightRAG"])

# LightRAG WebUI server URL (internal Docker network)
LIGHTRAG_SERVER_URL = os.getenv("LIGHTRAG_URL", os.getenv("LIGHTRAG_SERVER_URL", "http://lightrag:9621"))


async def _proxy_request(request: Request, path: str = ""):
    """Internal function to proxy requests to LightRAG server."""
    # Build target URL - proxy everything to LightRAG server
    if path:
        target_url = f"{LIGHTRAG_SERVER_URL}/{path}"
    else:
        target_url = f"{LIGHTRAG_SERVER_URL}/"
    
    # Get query parameters
    query_params = dict(request.query_params)
    
    # Get request body - handle DELETE requests with JSON body (like document deletion)
    body = None
    json_data = None
    content_type = request.headers.get("content-type", "").lower()
    
    if request.method in ["POST", "PUT", "PATCH", "DELETE"]:
        # Read body as bytes first (more reliable for DELETE requests)
        body_bytes = await request.body()
        
        if body_bytes:
            if "application/json" in content_type:
                # For JSON requests, parse and use json parameter for better compatibility
                try:
                    import json
                    json_data = json.loads(body_bytes.decode("utf-8"))
                except Exception as e:
                    # Fallback to raw body if JSON parsing fails
                    import logging
                    logger = logging.getLogger(__name__)
                    logger.warning(f"Failed to parse JSON body: {e}")
                    body = body_bytes
            else:
                body = body_bytes
    
    # Get headers (exclude host and connection)
    headers = dict(request.headers)
    headers.pop("host", None)
    headers.pop("connection", None)
    headers.pop("content-length", None)
    # Remove CORS headers that might interfere
    headers.pop("origin", None)
    headers.pop("referer", None)
    
    try:
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            # Use json parameter for JSON requests, content for others
            if json_data is not None:
                response = await client.request(
                    method=request.method,
                    url=target_url,
                    params=query_params,
                    json=json_data,
                    headers=headers,
                )
            else:
                response = await client.request(
                    method=request.method,
                    url=target_url,
                    params=query_params,
                    content=body,
                    headers=headers,
                )
            
            # Prepare response headers
            response_headers = dict(response.headers)
            # Remove headers that shouldn't be forwarded
            response_headers.pop("content-encoding", None)
            response_headers.pop("transfer-encoding", None)
            response_headers.pop("connection", None)
            
            # Fix potential None values in JSON responses for file_path field
            content = response.content
            content_type = response.headers.get("content-type", "")
            
            # Process JSON responses to fix validation errors (for both success and error responses)
            if "application/json" in content_type and content:
                try:
                    import json
                    data = json.loads(content.decode("utf-8"))
                    
                    # Recursively fix None file_path values
                    def fix_file_path(obj):
                        if isinstance(obj, dict):
                            # Fix file_path if it's None
                            if "file_path" in obj and obj["file_path"] is None:
                                obj["file_path"] = ""
                            # Also check for nested structures (items, results, data, etc.)
                            for key, value in obj.items():
                                if isinstance(value, (dict, list)):
                                    fix_file_path(value)
                                elif value is None and key == "file_path":
                                    obj[key] = ""
                        elif isinstance(obj, list):
                            for item in obj:
                                fix_file_path(item)
                    
                    fix_file_path(data)
                    content = json.dumps(data).encode("utf-8")
                    # Update content-length header
                    response_headers["content-length"] = str(len(content))
                except (json.JSONDecodeError, UnicodeDecodeError, Exception) as e:
                    # If JSON parsing fails, use original content
                    import logging
                    logging.warning(f"Failed to process JSON response: {e}")
                    pass
            
            # Return response with proper headers
            return StreamingResponse(
                iter([content]),
                status_code=response.status_code,
                headers=response_headers,
                media_type=content_type,
            )
    except httpx.ConnectError:
        raise HTTPException(
            status_code=503,
            detail="LightRAG server is not available. Make sure lightrag-webui service is running."
        )
    except httpx.TimeoutException:
        raise HTTPException(
            status_code=504,
            detail="LightRAG server request timeout"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Proxy error: {str(e)}")


@router.get("/")
@router.post("/")
@router.put("/")
@router.delete("/")
@router.patch("/")
@router.options("/")
@router.head("/")
async def proxy_lightrag_root(request: Request, current_user: dict = Depends(get_current_user)):
    """Proxy root requests to LightRAG server."""
    return await _proxy_request(request, "")


@router.get("/{path:path}")
@router.post("/{path:path}")
@router.put("/{path:path}")
@router.delete("/{path:path}")
@router.patch("/{path:path}")
@router.options("/{path:path}")
@router.head("/{path:path}")
async def proxy_lightrag_api(request: Request, path: str, current_user: dict = Depends(get_current_user)):
    """Proxy all requests to LightRAG API server (including WebUI static files)."""
    return await _proxy_request(request, path)

