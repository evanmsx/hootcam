"""HootCam entry point. Run this file, or use run.bat / run.sh."""

from hootcam import create_app

app = create_app()


if __name__ == "__main__":
    host = app.config["HOST"]
    port = app.config["PORT"]
    print("HootCam is running. Open http://{0}:{1} in your browser.".format(host, port))
    print("Press Ctrl+C to stop.")
    app.run(host=host, port=port, threaded=True)
