import os
import krpc

def connect():
    """Create kRPC connection using environment variables.

    Env vars:
      - KRPC_HOST (default: 127.0.0.1)
      - KRPC_RPC_PORT (default: 50000)
      - KRPC_STREAM_PORT (default: 50001)
    """
    host = os.getenv("KRPC_HOST", "127.0.0.1")
    rpc = int(os.getenv("KRPC_RPC_PORT", "50000"))
    stream = int(os.getenv("KRPC_STREAM_PORT", "50001"))
    return krpc.connect(
        name="ksp-jet-testbench",
        address=host,
        rpc_port=rpc,
        stream_port=stream,
        use_pregenerated_stubs=False,
    )
