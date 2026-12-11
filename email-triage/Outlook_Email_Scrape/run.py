#Harry Duncan - 40402546
#Harry Duncan was responsilbe for coding this entire file
import subprocess
import sys
import time
import signal

processes = []
stopping = False


def request_shutdown(signum, frame):#Harry Duncan - 40402546
    global stopping
    stopping = True


signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)


try:
    # Start the Outlook scraper API
    processes.append(
        subprocess.Popen([
            sys.executable, "-u", "-m", "uvicorn",
            "scrapetest:app",
            "--host", "0.0.0.0",
            "--port", "8000"
        ])
    )

    # Start the queue handler
    processes.append(
        subprocess.Popen([
            sys.executable, "-u", "queue_handler.py"
        ])
    )

    # Start the queue API
    processes.append(
        subprocess.Popen([
            sys.executable, "-u", "-m", "uvicorn",
            "index:app",
            "--host", "0.0.0.0",
            "--port", "8001"
        ])
    )

    print("All three components have started.")

    while not stopping:
        for process in processes:
            if process.poll() is not None:
                print(f"Process {process.pid} stopped unexpectedly.")
                stopping = True
                break

        time.sleep(1)

finally:
    print("Stopping all components...")

    for process in processes:
        if process.poll() is None:
            process.terminate()

    for process in processes:
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    print("All components stopped.")
