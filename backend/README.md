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

Include a dedicated `cassava-leaves/` source in the rejection data. A model is
not production-ready until it has at least 100 cassava examples, alongside a
diverse set of other non-cocoa uploads. This prevents cassava from being mapped
to CSSVD, anthracnose, or healthy cocoa simply because those are the only leaf
classes the model has learned.

Seed free-license public examples from Wikimedia Commons:

```powershell
python download_invalid_uploads.py --output-dir data/invalid-uploads/public-commons --max-per-query 20
```

The default downloader includes cassava, maize, taro, grape, hibiscus, papaya,
banana, and mango leaf searches. You can also collect a targeted batch:

```powershell
python download_invalid_uploads.py --output-dir data/invalid-uploads/cassava-commons --no-default-queries --query cassava-leaves="cassava leaf" --query cassava-leaves="Manihot esculenta leaf" --max-per-query 50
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
python download_plantvillage_negatives.py --output-dir data/invalid-uploads/plantvillage --max-per-class 90
python prepare_karaagro.py --source-dir data/karaagro-raw --output-dir data/cocoa-leaf --invalid-source-dir data/invalid-uploads --clear
```

To add reviewed negatives to an existing prepared dataset without rebuilding
the cocoa folders, run:

```powershell
python import_invalid_uploads.py --source-dir data/invalid-uploads/public-commons --source-dir data/invalid-uploads/plantvillage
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
python train_cnn.py --data-dir data/cocoa-leaf --backbone mobilenetv2 --epochs 12 --fine-tune-epochs 4
```

The default trainer now produces a four-class MobileNetV2 CNN candidate with
`cssvd`, `anthracnose`, `healthy`, and `not_cocoa_leaf` outputs. Its rejection
class is part of the CNN itself, so non-cocoa inputs are not forced into a
disease label. Do not point `COCOA_MODEL_PATH` at a candidate until its held-out
report has strong precision and recall for `not_cocoa_leaf` *and* acceptable
disease accuracy. Keep the deployed cocoa-species gate enabled even after
promotion: unknown plants should be rejected by both layers before disease
inference.

At runtime, CocoaGuard also loads a separate Cassava CropNet species gate from
TensorFlow Hub. Confident cassava results are rejected before the cocoa CNN is
called. Install backend dependencies before starting the API so this gate is
available:

```powershell
pip install -r requirements.txt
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
COCOA_MIN_PREDICTION_CONFIDENCE=0.60
COCOA_MIN_HEALTHY_CONFIDENCE=0.70
COCOA_SPECIES_GATE_ENABLED=true
COCOA_SPECIES_GATE_MODEL_PATH=models/cocoa-species-gate-v4.keras
COCOA_MIN_NOT_COCOA_SPECIES_CONFIDENCE=0.75
```

CSSVD and anthracnose predictions must reach 60% confidence, while healthy
predictions must reach 70%. Lower-confidence results are rejected rather than
shown as a cocoa diagnosis; raise either value further when the application
needs a stricter acceptance policy.

The leaf gate also rejects field-monocot clusters such as maize and stock-image
watermarks before disease inference. The primary cocoa-species gate is a
separate MobileNetV2 classifier trained to distinguish cocoa from non-cocoa
uploads. Train it after reviewing the rejection data, then restart the API so
it loads the generated local artifact:

```powershell
python train_species_model.py --data-dir data/cocoa-leaf --output models/cocoa-species-gate-v4.keras --not-cocoa-weight 2.0 --fine-tune-epochs 3
```

The old `train_species_gate.py` linear head is retained only as a fallback when
the MobileNet artifact is unavailable. These gates are defensive layers, not a
substitute for continual open-set training. Keep collecting reviewed
`not_cocoa_leaf` examples, especially field photos of common local crops, and
retrain the four-class disease model before promoting a new version.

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
