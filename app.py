from flask import Flask, render_template, request, jsonify
import speech_recognition as sr
import pyttsx3
import os
import webbrowser
import threading
import time
from urllib.parse import quote_plus

app = Flask(__name__)
engine = pyttsx3.init()
engine.setProperty('rate', 160)

# App shortcuts
apps = {
    "notepad": "notepad.exe",
    "calculator": "calc.exe",
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe"
}

# Shutdown needs a second, explicit command within this many seconds
CONFIRM_SECONDS = 30
shutdown_requested_at = None

# Threaded TTS
def speak(text):
    def run():
        engine.say(text)
        engine.runAndWait()
    thread = threading.Thread(target=run)
    thread.start()
    thread.join()

# Voice command
def listen_command():
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print("🎤 Listening...")
        audio = recognizer.listen(source)
    try:
        command = recognizer.recognize_google(audio)
        print(f"You said: {command}")
        return command.lower()
    except sr.UnknownValueError:
        return ""
    except Exception as e:
        print(f"Speech recognition error: {e}")
        return ""

# 🔍 Search file system for any file name
def find_file(filename, search_path="C:\\"):
    for root, dirs, files in os.walk(search_path):
        if filename.lower() in (f.lower() for f in files):
            return os.path.join(root, filename)
    return None

# 💡 Execute commands
def execute_command(command):
    global shutdown_requested_at
    command = command.lower().strip().rstrip(".!")

    # Confirm or cancel a pending shutdown
    requested_at, shutdown_requested_at = shutdown_requested_at, None
    if command == "confirm shutdown":
        if requested_at is None or time.monotonic() - requested_at > CONFIRM_SECONDS:
            return "No shutdown is waiting for confirmation."
        speak("Shutting down")
        os.system("shutdown /s /t 10")
        return "Shutting down in 10 seconds..."

    # Search online
    if command.startswith(("search ", "who is ")):
        query = command.removeprefix("search ").removeprefix("who is ").strip()
        speak(f"Searching for {query}")
        webbrowser.open(f"https://www.google.com/search?q={quote_plus(query)}")
        return f"Searching for {query}"

    # Open file
    if "open file" in command:
        filename = command.replace("open file", "").strip()
        if not filename:
            return "Please say or type the file name."
        speak(f"Searching for {filename}")
        filepath = find_file(filename)
        if filepath:
            try:
                os.startfile(filepath)
                return f"Opened file: {filepath}"
            except Exception as e:
                return f"Error opening file: {e}"
        else:
            return f"File not found: {filename}"

    # Open app
    for name, path in apps.items():
        if name in command:
            speak(f"Opening {name}")
            try:
                os.startfile(path)
                return f"Opening {name}"
            except Exception as e:
                return f"Error opening {name}: {e}"

    # Shutdown (only an exact command starts the confirmation)
    if command in ("shutdown", "shut down", "shutdown system", "shut down system"):
        shutdown_requested_at = time.monotonic()
        speak("Are you sure? Say confirm shutdown.")
        return 'Are you sure? Say or type "confirm shutdown" within 30 seconds.'

    # Exit
    if "exit" in command or "stop" in command:
        speak("Goodbye!")
        return "Assistant exiting..."

    return "Sorry, I can't perform that command."

# Routes
@app.route("/")
def index():
    return render_template("index.html")

@app.route("/listen", methods=["POST"])
def listen():
    # Requiring JSON stops other websites from triggering the microphone
    if not request.is_json:
        return jsonify(reply="Invalid request."), 400
    speak("Listening for your command...")
    command = listen_command()
    if not command:
        return jsonify(user="", reply="Sorry, I did not catch that.")
    result = execute_command(command)
    return jsonify(user=command, reply=result)

@app.route("/manual", methods=["POST"])
def manual():
    data = request.get_json()
    command = data.get("command", "")
    speak(f"Executing: {command}")
    result = execute_command(command)
    return jsonify(reply=result)

if __name__ == "__main__":
    app.run(debug=False)
