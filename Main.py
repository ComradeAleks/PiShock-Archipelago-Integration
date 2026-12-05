import asyncio
import traceback
import atexit
import sys
from websockets.exceptions import WebSocketException
from utils import DuplicateKeyError, PiShockAuthError, pause_then_exit
import settings

try:
    import arc_connect
except DuplicateKeyError as ex:
    print(ex)
    pause_then_exit(1)
except ValueError as ex:
    print(f"Config schema error: {ex}")
    pause_then_exit(1)
except PiShockAuthError as ex:
    print(ex)
    pause_then_exit(1)

# Store the shocker client globally
shocker_client = None

def handle_exit(signum=None, frame=None):
    terminate_archipelago()
    print("Exiting...")
    sys.exit(0)

def terminate_archipelago():
    """Terminate the Archipelago subprocess if it's running."""
    global archipelago_process, stop_output_thread
    stop_output_thread = True
    if archipelago_process and archipelago_process.poll() is None:
        archipelago_process.terminate()
        archipelago_process.wait()
        archipelago_process = None

atexit.register(lambda: print("Program exited normally."))

# Establish connection at program start
async def run():
    global shocker_client
    retry_delay = 5

    if settings.backends["pishock"]:
        from pishock_websocket2 import PiShockClient  # Import here to avoid circular imports
        shocker_client = PiShockClient()
    elif settings.backends["openshock"]:
        from openshock_client import OpenShockClient
        shocker_client = OpenShockClient()
    else:
        print("No valid backend found!")
        pause_then_exit(1)

    await shocker_client.connect()
    while True:
        connected_successfully = []
        try:
            await arc_connect.archipelago_client(shocker_client, connected_successfully)
        except arc_connect.ArchipelagoConnectionRefused as ex:
            print(f"Fatal archipelago connection error: {ex}")
            raise
        except (WebSocketException, OSError, ConnectionError) as ex:
            if any(connected_successfully):
                retry_delay = 5                
            print(f"Connection failed: {ex} {type(ex)}, retrying in {retry_delay} seconds.")
            await asyncio.sleep(retry_delay)
            retry_delay = min(retry_delay * 2, 600)

try:
    import win32api
    import win32con
except ImportError:
    pass # On other platforms, doing this on KeyboardInterrupt should be enough.
else:
    def on_close_event(ctrl_type):
        if ctrl_type == win32con.CTRL_CLOSE_EVENT:
            print("Window is being closed. Running cleanup...")
            handle_exit()
            with open("log.txt", "a") as f:
                f.write("Window closed by user.\n")
            return True
        return False

    win32api.SetConsoleCtrlHandler(on_close_event, True)

def main():
    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print("Caught KeyboardInterrupt. Exiting...")
        terminate_archipelago()
        sys.exit(0)
    except arc_connect.ArchipelagoConnectionRefused:
        pause_then_exit(1)
    except PiShockAuthError as ex:
        print(ex)
        pause_then_exit(1)
        
if __name__ == "__main__":
    main()
