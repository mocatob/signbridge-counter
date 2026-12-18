# SignBridge Counter

Two-way accessible service counter for Deaf visitors and hearing staff, built for the Sign-Speak IRIS 5 Hackathon.

## Problem
Clinics, banks, schools and government counters expect speech or typing. Deaf visitors are forced to write notes, bring an interpreter, or wait for a specialist desk.

## What it does
1. Visitor signs to a counter tablet or uploads a signing video.
2. Sign-Speak IRIS 5 (`iris.5.glance`) translates signing to large readable text for staff.
3. Staff types a reply.
4. Reply returns as signing avatar video (`POST /sign/generations`), speech (`POST /audio/speech`), and large text.
5. One-tap common phrases and a queue ticket keep the flow fast under stress.

## Run
```bash
python3 app.py
# open http://127.0.0.1:8765
```

## Live Sign-Speak mode
```bash
SIGN_SPEAK_API_KEY=your_key python3 app.py
```
The key stays on the server. Endpoints used: `POST /sign/translations`, `POST /sign/generations`, `POST /audio/speech`. Without a key the app runs in clearly labelled demo mode so judges can test the full counter flow; demo mode never claims live recognition.

## Tests
```bash
python3 -m unittest discover -s tests -v
```

## Accessibility
Large text output, aria-live regions, visible focus, keyboard-friendly controls, high contrast, no visitor account, common-phrase shortcuts.

## New work
All prototype code, UI, counter workflow, tests and submission material were created during the hackathon period.
