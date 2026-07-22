import argparse

import uvicorn

from src.api.app import app


def main():
    parser = argparse.ArgumentParser(description="FastAPI WebUI for Browser Agent")
    parser.add_argument("--ip", type=str, default="127.0.0.1", help="IP address to bind to")
    parser.add_argument("--port", type=int, default=7788, help="Port to listen on")
    parser.add_argument("--reload", action="store_true", help="Reload on source changes")
    args = parser.parse_args()
    uvicorn.run(
        "src.api.app:app",
        host=args.ip,
        port=args.port,
        reload=args.reload,
        ws="none",
    )


if __name__ == '__main__':
    main()
