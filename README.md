# CocoaGuard

CocoaGuard is a Next.js frontend plus a FastAPI CNN inference backend for
cocoa leaf disease classification.

The app supports:

- Uploading cocoa leaf images.
- Running CNN classification through `POST /predict`.
- Returning disease class, confidence, description, recommendation, and model
  metadata.
- Tracking prediction history and dashboard analytics when connected to the
  full API surface.
- Running locally with the included FastAPI development API for auth, activity
  logging, prediction history, and CNN inference.

## Farmer Workflow

1. Farmer takes a photo of a cocoa leaf.
2. Farmer uploads it on CocoaGuard.
3. The CNN model analyses the image.
4. CocoaGuard returns the disease name, confidence percentage, and treatment
   recommendation.
5. The result is saved to the farmer's prediction history.
6. The farmer can mark a prediction as correct, wrong disease, not a cocoa
   leaf, or poor photo for dataset review.
7. The dashboard shows farm health trends from saved scan history.

The CNN model is trained/exported from cocoa leaf classes prepared with the
KaraAgroAI Cocoa Dataset.

## Local Frontend

```powershell
npm install
npm run dev
```

The frontend is local-first. If `NEXT_PUBLIC_API_URL` is not set, it uses:

```txt
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Set `NEXT_PUBLIC_API_URL` only when you want the frontend to talk to a different
API host.

Optional: set `NEXT_PUBLIC_SITE_URL` when you want metadata and Open Graph URLs
to resolve somewhere other than `http://localhost:3000`.

If you open the frontend from a LAN address such as
`http://192.168.149.20:3000`, Next.js dev assets are allowed for that origin by
default. Add more LAN hostnames with:

```txt
NEXT_ALLOWED_DEV_ORIGINS=192.168.149.21,192.168.149.22
```

## CNN Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Train/export the CNN model after placing images into:

```txt
backend/data/cocoa-leaf/
  cssvd/
  anthracnose/
  healthy/
  not_cocoa_leaf/
```

The `not_cocoa_leaf` class is the invalid-upload rejection class. Add cocoa
pods, stems, branches, people, screenshots, other plants, blurry photos, and
wide farm photos here so the CNN learns to reject images that are not close-up
cocoa leaf scans.

You can seed free-license public examples from Wikimedia Commons:

```powershell
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --max-per-query 20
```

For smaller targeted batches:

```powershell
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --no-default-queries --query cocoa-pods="cocoa pod" --max-per-query 10
```

The downloader stores source URLs, license names, attribution text, dimensions,
and checksums in `data/invalid-uploads/public-commons/manifest.json`.

Or download and prepare KaraAgroAI Cocoa:

```powershell
cd backend
pip install -r requirements-data.txt
python download_karaagro.py --output-dir data/karaagro-raw
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --max-per-query 20
python prepare_karaagro.py --source-dir data/karaagro-raw --output-dir data/cocoa-leaf --invalid-source-dir data/invalid-uploads --clear
```

Run training:

```powershell
python train_cnn.py --data-dir data/cocoa-leaf --epochs 25
```

Training creates a stratified train/validation/test split when the dataset uses
flat class folders. You can also provide an explicit split structure:

```txt
backend/data/cocoa-leaf/
  train/cssvd/
  train/anthracnose/
  train/healthy/
  train/not_cocoa_leaf/
  validation/...
  test/...
```

Start the local API:

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Account, history, dashboard, and image upload all require this backend to be
running locally at `http://localhost:8000`.

The backend expects the trained model at:

```txt
backend/models/cnn-cocoa-leaf-v1.keras
```

Training also exports:

```txt
backend/models/cnn-cocoa-leaf-v1.labels.json
backend/models/cnn-cocoa-leaf-v1.metrics.json
backend/models/cnn-cocoa-leaf-v1.confusion-matrix.csv
```

If the model is missing, `/predict` returns `503` instead of producing fake
results.

For invalid uploads, `/predict` first applies a close-up single-leaf image gate.
This gate rejects screenshots, object photos, plant clusters, and images where
one elongated cocoa-like leaf does not dominate the frame. It is only a safety
layer: a 3-class CNN trained on `cssvd`, `anthracnose`, and `healthy` is still
forced to classify random leaves as one of those classes. For production,
collect many `not_cocoa_leaf` examples and retrain/export a 4-class model.

The local backend uses an in-memory development store for users, activities,
predictions, and feedback. Data resets when the backend restarts.

## API Contract

The frontend sends:

```txt
POST /predict
multipart: image, model=cnn-cocoa-leaf-v1, modelArchitecture=cnn
```

The backend returns:

```json
{
  "id": "pred-...",
  "date": "2026-06-03T00:00:00+00:00",
  "disease": "CSSVD",
  "diseaseId": "cssvd",
  "confidence": 94.2,
  "description": "...",
  "recommendation": "...",
  "model": {
    "id": "cnn-cocoa-leaf-v1",
    "label": "Cocoa Leaf CNN",
    "architecture": "cnn",
    "architectureName": "Convolutional Neural Network",
    "version": "1.0"
  }
}
```

Prediction feedback is submitted against saved scans:

```txt
POST /predictions/{predictionId}/feedback
GET /predictions/feedback
```

Feedback records include the predicted class, confidence, model metadata,
review status, corrected label, optional notes, and the saved image URL so the
scan can later be reviewed for training data.
