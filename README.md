# AI Celebrity Face Matcher – Hero, Heroine & Villain Detection

An AI-powered web application that analyzes a user-uploaded portrait and identifies their closest facial resemblances across Indian cinema's **Hero**, **Heroine**, and **Villain** archetypes.

## Features

- **Cinematic 3-Page Experience**:
  1. **Home / Image Upload** (`index.html`): Drag-and-drop or file-select portrait upload (`JPG`, `JPEG`, `PNG`, `WEBP`) with live preview, remove/change controls, and pre-analysis face validation.
  2. **AI Face Analysis** (`analysis.html`): Real-time scanning beam, facial landmark overlay, and 5-stage progress indicator driven by actual backend processing status.
  3. **Final Celebrity Matches** (`results.html`): Three consistent cinematic portrait cards displaying only **Category**, **Celebrity Photograph**, and **Celebrity Full Name**.
- **Biometric Face Matching**:
  - Uses **InsightFace** (`buffalo_l`) for face detection, 2D facial landmark extraction, and 512-dimensional L2-normalized facial embeddings.
  - Compares embeddings against a curated Indian cinema reference dataset (Tamil, Telugu, Malayalam, Kannada, Hindi) using **cosine similarity**.
  - Optional **Gemini Vision API** visual quality check when `GEMINI_API_KEY` is configured in `.env`.
- **Privacy & Performance**:
  - Temporary user photographs are deleted immediately after processing.
  - Per-upload cryptographic tokens prevent unauthorized access to temporary previews or results.
  - Reference celebrity embeddings are cached on disk (`celebrity_dataset/embeddings_cache.npz`).

## Project Structure

```text
├── frontend/
│   ├── index.html
│   ├── analysis.html
│   ├── results.html
│   ├── css/style.css
│   └── js/
│       ├── upload.js
│       ├── analysis.js
│       └── results.js
├── backend/
│   ├── app.py
│   ├── config.py
│   ├── face_detector.py
│   ├── face_matcher.py
│   ├── celebrity_database.py
│   ├── requirements.txt
│   ├── routes/
│   │   ├── upload.py
│   │   └── analysis.py
│   └── scripts/
│       └── fetch_celebrities.py
├── celebrity_dataset/
│   ├── hero/
│   ├── heroine/
│   ├── villain/
│   └── celebrities.json
├── tests/
│   └── test_api.py
├── .env.example
├── .gitignore
└── README.md
```

## Installation & Setup

1. **Install Python dependencies**:
   ```bash
   pip install -r backend/requirements.txt
   ```

2. **Configure environment variables**:
   Copy `.env.example` to `.env` and optionally add your `GEMINI_API_KEY`:
   ```bash
   cp .env.example .env
   ```

3. **(Optional) Refresh celebrity reference dataset**:
   The dataset in `celebrity_dataset/` is pre-populated. To re-fetch or expand it:
   ```bash
   python backend/scripts/fetch_celebrities.py
   ```
   To add a new celebrity manually, place their portrait in `celebrity_dataset/<category>/` and add an entry to `celebrity_dataset/celebrities.json`. Embeddings are cached automatically on startup.

## Running the Application

Start the Flask server from the project root:

```bash
python backend/app.py
```

Open your browser at `http://127.0.0.1:5000`.

## Running Tests

```bash
pytest -v
```
