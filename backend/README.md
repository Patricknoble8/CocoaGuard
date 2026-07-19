# CocoaGuard CNN Backend

FastAPI service for CNN-based cocoa leaf disease inference.

It also includes a small in-memory development API for auth, activities, and
prediction history so the existing frontend can run locally end to end. Replace
that development store with a persistent database and production auth before
deployment.

The frontend sends images to `POST /predict` with:

```txt
model=cnn-cocoa-leaf-v1
modelArchitecture=cnn
```

This backend loads `models/cnn-cocoa-leaf-v1.keras`, preprocesses the uploaded
image, runs CNN inference, and returns the JSON shape expected by the Next.js
frontend.

The intended farmer workflow is: cocoa leaf photo, upload to CocoaGuard, CNN
analysis, disease name with confidence and treatment recommendation, saved
history, feedback for wrong predictions, and dashboard farm health trends.

## Setup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Train the CNN

Prepare a dataset with this exact folder structure:

```txt
backend/data/cocoa-leaf/
  cssvd/
  anthracnose/
  healthy/
  not_cocoa_leaf/
```

`not_cocoa_leaf` is the rejection class. Fill it with invalid uploads such as
cocoa pods, stems, branches, people, screenshots, other plants, blurry photos,
and wide farm photos. Without this class, the classifier is forced to map bad
uploads to one of the disease/healthy classes.

Seed free-license public examples from Wikimedia Commons:

```powershell
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --max-per-query 20
```

For smaller targeted batches:

```powershell
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --no-default-queries --query cocoa-pods="cocoa pod" --max-per-query 10
```

The downloader writes `data/invalid-uploads/public-commons/manifest.json` with
source URLs, license names, attribution text, image dimensions, and SHA-256
checksums. Treat this as a starter set, then add your own phone photos from
real farm conditions.

For KaraAgroAI Cocoa, download the raw dataset and convert its Supervisely
object-detection annotations into cropped CNN classification folders:

```powershell
pip install -r requirements-data.txt
python download_karaagro.py --output-dir data/karaagro-raw
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --max-per-query 20
python prepare_karaagro.py --source-dir data/karaagro-raw --output-dir data/cocoa-leaf --invalid-source-dir data/invalid-uploads --clear
```

The converter maps:

```txt
cocoa-swollen-shoot-virus-leaf -> cssvd
anthracnose-leaf               -> anthracnose
healthy-cocoa-leaf             -> healthy
```

Images supplied through `--invalid-source-dir` are copied into
`not_cocoa_leaf`.

Then run:

```powershell
python train_cnn.py --data-dir data/cocoa-leaf --dry-run
python train_cnn.py --data-dir data/cocoa-leaf --epochs 25
```

By default, the trainer stops if dataset readiness warnings are present. Use
`--allow-unready-training` only for experiments when you understand the model
quality risk.

The dry run prints train/validation/test split counts, capped class weights,
and readiness warnings before any expensive training starts. Treat warnings
about `not_cocoa_leaf`, tiny validation/test splits, or heavy imbalance as
blocking for production use. The trainer applies class weights by default so a
large disease class cannot completely drown out smaller classes, but class
weights are only a mitigation. They do not replace collecting diverse real
negative examples.

Useful training knobs:

```powershell
# Fast experiment without using every disease image.
python train_cnn.py --data-dir data/cocoa-leaf --max-images-per-class 1000 --epochs 5

# Final-ish run once every class, especially not_cocoa_leaf, has enough data.
python train_cnn.py --data-dir data/cocoa-leaf --image-size 224 --epochs 25
```

When the dataset uses flat class folders, training creates a stratified
train/validation/test split internally. You can also provide explicit split
folders:

```txt
data/cocoa-leaf/
  train/cssvd/
  train/anthracnose/
  train/healthy/
  train/not_cocoa_leaf/
  validation/...
  test/...
```

The script exports:

```txt
backend/models/cnn-cocoa-leaf-v1.keras
backend/models/cnn-cocoa-leaf-v1.labels.json
backend/models/cnn-cocoa-leaf-v1.metrics.json
backend/models/cnn-cocoa-leaf-v1.confusion-matrix.csv
```

After training, you can render the report figures with:

```powershell
python generate_result_figures.py --metrics models/cnn-cocoa-leaf-v1.metrics.json --model models/cnn-cocoa-leaf-v1.keras --gradcam-image data/cocoa-leaf/healthy/<sample-image>.jpg
```

That command writes `training_accuracy.png`, `loss.png`, `confusion_matrix.png`, `roc_curve.png`, and a Grad-CAM overlay into the metrics folder. If you only want the plots from the exported report, omit `--model` and `--gradcam-image`.

Do not promote a newly trained model until the metrics report and confusion
matrix show acceptable per-class precision/recall, especially for
`not_cocoa_leaf`. A high aggregate accuracy can still hide a model that fails
on the rejection class.

## Run the API

```powershell
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Health check:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

If the model file is missing, `/predict` returns `503` with a clear message
instead of returning fake predictions.

Before CNN inference, `/predict` applies a close-up single-leaf gate. The gate
rejects uploads that look like screenshots, object photos, plant clusters, or
images where one leaf does not dominate the frame. Tune it with:

```txt
COCOA_MIN_DOMINANT_LEAF_RATIO=0.45
COCOA_MAX_LEAF_COMPONENTS=3
COCOA_MIN_PRIMARY_LEAF_RATIO=0.62
COCOA_MIN_PRIMARY_LEAF_COVERAGE=0.30
COCOA_MIN_LEAF_ELONGATION=1.35
COCOA_MAX_LEAF_ELONGATION=5.75
COCOA_MIN_PRIMARY_LEAF_FILL_RATIO=0.38
COCOA_MAX_PRIMARY_LEAF_EDGE_COMPLEXITY=7.25
```

This is a defensive safety layer, not a substitute for open-set training. A
3-class model trained only on `cssvd`, `anthracnose`, and `healthy` is forced to
map random leaves into one of those classes. For production, collect many
`not_cocoa_leaf` examples and retrain/export a 4-class model.

The local CORS defaults allow `localhost`, `127.0.0.1`, and local
`192.168.x.x` Next.js dev origins on ports `3000` through `3009`. Override with
`COCOA_CORS_ORIGINS` or `COCOA_CORS_ORIGIN_REGEX` when your LAN address differs.

Local accounts, prediction history, and prediction feedback are stored in
memory and reset whenever the backend restarts.

## Prediction feedback

Saved predictions can receive farmer feedback:

```txt
POST /predictions/{predictionId}/feedback
GET /predictions/feedback
```

The feedback payload accepts `feedbackType`, `actualLabel`, and optional
`notes`. Each queued record stores the original predicted class, confidence,
model metadata, review status, and image URL. Use this queue to review false
positives such as cocoa pods, screenshots, blurry images, and wrong disease
labels before adding them to future training folders.

## Frontend integration

The frontend defaults to this local backend host:

```txt
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Only set `NEXT_PUBLIC_API_URL` when you need to override that local default.

If your app already has a separate auth/profile backend, keep that backend as
the main API and proxy only `/predict` to this service from there.
