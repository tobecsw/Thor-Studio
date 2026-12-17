import asyncio,os,sys,socket
from pathlib import Path
from thor_studio import managed,features,runtime_hooks
async def serve():
    import uvicorn
    features.activate_output()
    runtime_hooks.before_import()
    from studio import app as upstream
    runtime_hooks.install_app(upstream)
    upstream.OUTPUT_DIR=Path(os.environ["THOR_OUTPUT_ROOT"])
    upstream.UPLOAD_DIR=upstream.OUTPUT_DIR/"uploads"
    for r in upstream.app.routes:
        if getattr(r,"path",None)=="/outputs":
            r.app.directory=str(upstream.OUTPUT_DIR)
            r.app.all_directories=[str(upstream.OUTPUT_DIR)]
    runtime_hooks.install_routes(upstream)
    runtime_hooks.check_native_integrity(upstream)
    features.register(upstream.app,upstream,managed)
    managed.POST.update({"/api/update/restart","/api/update/rollback"})
    managed.protect(upstream.app)
    socks=[]
    try:
        for host in os.environ.get("THOR_STUDIO_BIND","127.0.0.1").split(","):
            sock=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            sock.bind((host.strip(),int(os.environ["THOR_STUDIO_PORT"])))
            sock.listen(128);sock.setblocking(False);socks.append(sock)
        server=uvicorn.Server(uvicorn.Config(upstream.app,proxy_headers=False,workers=1))
        upstream._UVICORN_SERVER=server
        core=getattr(upstream,"_core_context",None)
        if core is not None:core._UVICORN_SERVER=server
        await server.serve(sockets=socks)
        code=getattr(upstream,"_EXIT_CODE_OVERRIDE",None) or (getattr(core,"_EXIT_CODE_OVERRIDE",None) if core is not None else None)
        if code is not None:raise SystemExit(code)
    finally:
        for sock in socks:sock.close()
if __name__=="__main__":asyncio.run(serve())
